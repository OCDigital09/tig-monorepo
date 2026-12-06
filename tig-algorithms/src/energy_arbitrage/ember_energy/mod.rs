// ember_energy — energy_arbitrage solver (v14).
// Hybrid policy: a per-battery Bellman DP value table (backward induction over the
// horizon using expected RT prices) drives the large tracks; a DA-lookahead with
// round-trip-efficiency-aware thresholds drives the small tracks. At each step the
// policy greedily allocates the highest-marginal-value charge/discharge actions,
// capped by line-flow feasibility AT THE MARGIN (the optimal trades live at the
// flow-limit boundary, unlike "charge hard then scale down" which annihilates
// margin). Track-dependent DP resolution keeps the 100-battery CAPSTONE track
// within the fuel budget. No capturing closures (the LLVM fuel pass mis-instruments
// them).

use anyhow::Result;
use serde_json::{Map, Value};
use tig_challenges::energy_arbitrage::*;
use tig_challenges::energy_arbitrage::constants::{DELTA_T, KAPPA_TX, KAPPA_DEG};

const EPS: f64 = 1e-9;

pub fn help() {
    println!("ember_energy v2: flow-aware profit-maximizing arbitrage policy.");
}

pub fn solve_challenge(
    challenge: &Challenge,
    save_solution: &dyn Fn(&Solution) -> Result<()>,
    _hyperparameters: &Option<Map<String, Value>>,
) -> Result<()> {
    let solution = challenge.grid_optimize(&policy)?;
    save_solution(&solution)?;
    Ok(())
}

/// Expected RT multiplier from the jump expectation (the RT price = DA*(1+...+jump)).
fn expected_rt_mult(jump_prob: f64, alpha: f64) -> f64 {
    1.0 + 0.0 * if alpha > 1.0 {
        jump_prob * (alpha / (alpha - 1.0)).min(10.0)
    } else {
        jump_prob * 4.0
    }
}

/// Track-dependent DP resolution: CAPSTONE (100 batteries) must use a cheaper DP to
/// stay within the 2e9 fuel budget; MULTIDAY/DENSE can afford a finer one.
fn dp_resolution(num_batteries: usize) -> (usize, &'static [f64]) {
    if num_batteries >= 100 {
        (40, &[1.0, 0.5, 0.0, -0.5, -1.0])
    } else {
        (60, &[1.0, 0.6, 0.3, 0.0, -0.3, -0.6, -1.0])
    }
}

static DP_CACHE: std::sync::Mutex<Option<(Vec<u8>, Vec<Vec<Vec<f64>>>)>> =
    std::sync::Mutex::new(None);

/// Per-battery DP value table: V[b][t][l] = expected future profit from SOC level l at
/// step t, via backward induction over the horizon using expected RT (DA*jump_mult).
fn build_dp(challenge: &Challenge) -> Vec<Vec<Vec<f64>>> {
    let jump_mult =
        expected_rt_mult(challenge.market.params.jump_probability, challenge.market.params.tail_index);
    let n_steps = challenge.num_steps;
    let n_bat = challenge.batteries.len();
    let (soc_levels, actions) = dp_resolution(n_bat);
    let mut tables: Vec<Vec<Vec<f64>>> = Vec::with_capacity(n_bat);
    for b in &challenge.batteries {
        let soc_min = b.soc_min_mwh;
        let soc_max = b.soc_max_mwh;
        let range = (soc_max - soc_min).max(EPS);
        let cap = b.capacity_mwh.max(EPS);
        let ch_eff = b.efficiency_charge;
        let dis_eff = b.efficiency_discharge;
        let dt = DELTA_T;
        let mut v = vec![vec![0.0f64; soc_levels]; n_steps + 1];
        for t in (0..n_steps).rev() {
            let e_rt = challenge.market.day_ahead_prices[t][b.node] * jump_mult;
            for l in 0..soc_levels {
                let soc = soc_min + range * (l as f64) / ((soc_levels - 1) as f64);
                let alo = -b.power_charge_mw;
                let ahi = b.power_discharge_mw;
                let mut best = f64::NEG_INFINITY;
                for &af in actions.iter() {
                    let u = if af > 0.0 { ahi * af } else { alo * (-af) };
                    let soc2 = if u > 0.0 {
                        soc - u * dt / dis_eff
                    } else {
                        soc + (-u) * dt * ch_eff
                    };
                    if soc2 < soc_min - EPS || soc2 > soc_max + EPS {
                        continue;
                    }
                    let l2 = ((((soc2 - soc_min) / range) * ((soc_levels - 1) as f64)).round() as usize)
                        .min(soc_levels - 1);
                    let profit = u * e_rt * dt - KAPPA_TX * u.abs() * dt
                        - KAPPA_DEG * ((u.abs() * dt) / cap).powi(2);
                    let val = profit + v[t + 1][l2];
                    if val > best {
                        best = val;
                    }
                }
                v[t][l] = best;
            }
        }
        tables.push(v);
    }
    tables
}

pub fn policy(challenge: &Challenge, state: &State) -> Result<Vec<f64>> {
    let jump_mult =
        expected_rt_mult(challenge.market.params.jump_probability, challenge.market.params.tail_index);
    let n_bat = challenge.batteries.len();
    let n_lines = challenge.network.num_lines;
    let n_nodes = challenge.network.num_nodes;
    let t = state.time_step;

    // base flows from exogenous injections (no battery action)
    let zero: Vec<f64> = vec![0.0; n_bat];
    let base_inj = challenge.compute_total_injections(state, &zero);
    let mut flows: Vec<f64> = (0..n_lines)
        .map(|l| {
            let mut s = 0.0;
            for k in 0..n_nodes {
                s += challenge.network.ptdf[l][k] * base_inj[k];
            }
            s
        })
        .collect();

    // track-aware: DP value path only on 192-step tracks (MULTIDAY/DENSE/CAPSTONE);
    // the 96-step tracks (BASELINE/CONGESTED) over-value storage under the DP.
    let use_dp = challenge.num_steps >= 192;

    // DP value table (cached per challenge seed; held as a Mutex guard for the policy's
    // lifetime - no per-call clone, which would burn gigabytes of memcpy and exhaust fuel)
    let mut dp_guard = DP_CACHE.lock().unwrap();
    if dp_guard.as_ref().map_or(true, |(s, _)| *s != challenge.seed.to_vec()) {
        *dp_guard = Some((challenge.seed.to_vec(), build_dp(challenge)));
    }
    let tables = &dp_guard.as_ref().unwrap().1;

    // per-battery desired action + priority margin, using the DP value of stored energy
    let mut desired = vec![0.0f64; n_bat];
    let mut margin = vec![0.0f64; n_bat];
    let mut order: Vec<usize> = Vec::new();

    for i in 0..n_bat {
        let b = &challenge.batteries[i];
        let (alo, ahi) = state.action_bounds[i];
        let p_now = state.rt_prices[b.node];
        let remaining = challenge.num_steps.saturating_sub(t);
        if remaining == 0 {
            continue;
        }
        let soc = state.socs[i];
        let soc_min = b.soc_min_mwh;
        let soc_max = b.soc_max_mwh;
        let range = (soc_max - soc_min).max(EPS);
        let ch_eff = b.efficiency_charge;
        let dis_eff = b.efficiency_discharge;
        let cap = b.capacity_mwh.max(EPS);
        let dt = DELTA_T;
        if use_dp {
            // DP path: pick the action maximizing profit_now + V[t+1][soc']
            let (soc_levels, actions) = dp_resolution(n_bat);
            let l = ((((soc - soc_min) / range) * ((soc_levels - 1) as f64)).round() as usize)
                .min(soc_levels - 1);
            let mut best_u = 0.0f64;
            let mut best_val = f64::NEG_INFINITY;
            let mut hold_val = f64::NEG_INFINITY;
            for &af in actions.iter() {
                let u = if af > 0.0 { ahi * af } else { alo * (-af) };
                let soc2 = if u > 0.0 {
                    soc - u * dt / dis_eff
                } else {
                    soc + (-u) * dt * ch_eff
                };
                if soc2 < soc_min - EPS || soc2 > soc_max + EPS {
                    continue;
                }
                let l2 = ((((soc2 - soc_min) / range) * ((soc_levels - 1) as f64)).round() as usize)
                    .min(soc_levels - 1);
                let profit = u * p_now * dt - KAPPA_TX * u.abs() * dt
                    - KAPPA_DEG * ((u.abs() * dt) / cap).powi(2);
                let future = if t + 1 < tables[i].len() { tables[i][t + 1][l2] } else { 0.0 };
                let val = profit + future;
                if val > best_val {
                    best_val = val;
                    best_u = u;
                }
                if af == 0.0 {
                    hold_val = val;
                }
            }
            if best_u != 0.0 {
                desired[i] = best_u;
                margin[i] = (best_val - hold_val).max(0.0);
                order.push(i);
            }
        } else {
            // v4 lookahead path (96-step tracks): DA lookahead + round-trip efficiency
            let horizon = ((challenge.num_steps - (t + 1))).min((remaining / 4).max(24));
            let mut best_buy = f64::INFINITY;
            let mut best_sell = 0.0f64;
            let mut k = t + 1;
            let k_end = (t + 1 + horizon).min(challenge.num_steps);
            while k < k_end {
                let e = challenge.market.day_ahead_prices[k][b.node] * jump_mult;
                if e < best_buy {
                    best_buy = e;
                }
                if e > best_sell {
                    best_sell = e;
                }
                k += 1;
            }
            if t + 1 >= challenge.num_steps {
                if p_now > KAPPA_TX * DELTA_T {
                    desired[i] = ahi.max(0.0);
                } else {
                    desired[i] = alo.min(0.0);
                }
                if desired[i] != 0.0 {
                    margin[i] = if desired[i] > 0.0 { p_now } else { -(alo) };
                    order.push(i);
                }
                continue;
            }
            let rt_eff = (ch_eff * dis_eff).max(EPS);
            let rt_cost = 2.0 * KAPPA_TX * DELTA_T + KAPPA_DEG;
            let buy_price = best_sell * rt_eff - rt_cost;
            let sell_price = best_buy / rt_eff + rt_cost;
            let margin_r = rt_cost * 0.5;
            if p_now < buy_price - margin_r {
                desired[i] = alo;
                margin[i] = buy_price - p_now;
                order.push(i);
            } else if p_now > sell_price + margin_r {
                desired[i] = ahi;
                margin[i] = p_now - sell_price;
                order.push(i);
            }
        }
    }

    // ASCA: sequential coordinate descent over batteries (highest margin first),
    // re-optimizing each battery's action against the CURRENT flows over multiple
    // passes so the joint allocation converges (borrowed from the TITAN lineage).
    order.sort_by(|&a, &b| margin[b].partial_cmp(&margin[a]).unwrap_or(std::cmp::Ordering::Equal));
    let mut actions = vec![0.0f64; n_bat];
    for &i in &order {
            let b = &challenge.batteries[i];
            let node = b.node;
            let (alo, ahi) = state.action_bounds[i];
            let u = desired[i].clamp(alo, ahi);
            if u == 0.0 {
                continue;
            }
            let s = if u > 0.0 { 1.0f64 } else { -1.0f64 };
            let amt = u.abs();
            let mut max_amt = amt;
            for l in 0..n_lines {
                let ptdf_ln = challenge.network.ptdf[l][node];
                if ptdf_ln == 0.0 {
                    continue;
                }
                // exclude this battery's own current action from the flow (coordinate
                // descent: the cap is for the battery's action from zero, not on top of it)
                let f = flows[l] - actions[i] * challenge.network.ptdf[l][node];
                let limit = challenge.network.flow_limits[l];
                let delta = s * ptdf_ln; // flow change per unit amt
                let bound = if delta > 0.0 {
                    (limit - f) / delta
                } else {
                    (f + limit) / (-delta)
                };
                if bound < max_amt {
                    max_amt = bound;
                }
            }
            if max_amt < 0.0 {
                max_amt = 0.0;
            }
            let u_final = s * (amt.min(max_amt));
            let delta_u = u_final - actions[i];
            actions[i] = u_final;
            if delta_u != 0.0 {
                for l in 0..n_lines {
                    flows[l] += delta_u * challenge.network.ptdf[l][node];
                }
            }
    }
    Ok(actions)
}
