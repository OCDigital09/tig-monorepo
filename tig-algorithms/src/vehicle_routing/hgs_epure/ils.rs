//! ILS skeleton — the separated-engine solver.
//!
//! Design: `references/new-solver-design.md`. The whole point is ONE thing `hgs_epure` cannot do:
//! keep REPAIR and PROGRESS as distinct components. There, one sub-GA does both jobs, so
//! strengthening it erases perturbations and weakening it stops progress (measured 3 ways:
//! -7842 / -9325 / -14822 with the incumbent frozen when the repair was bounded).
//!
//! Here:
//!   destroy  = random customer removal          (SEPARATE code, deliberately worse)
//!   repair   = greedy reinsertion               (cheap; NOT a local search, leaves work for LS)
//!   progress = bounded local search             (a local improver, not the quality engine)
//!   accept   = LAHC with the CORRECT update schedule (buffer advances ONCE PER ITERATION)
//!   save     = a separate monotone best, so the search can waste fuel but never lose quality
//!
//! Gate: `params.ils_mode > 0`. At 0 the stock path is taken and nothing here runs.

use anyhow::Result;
use rand::rngs::SmallRng;
use rand::Rng;
use rand::SeedableRng;
use std::sync::Arc;
use std::time::Instant;

use super::constructive::Constructive;
use super::individual::Individual;
use super::local_search::LocalSearch;
use super::params::Params;
use super::problem::Problem;
use super::stopping::Stopping;
use tig_challenges::vehicle_routing::*;

unsafe extern "C" {
    static __fuel_remaining: u64;
}

#[inline(always)]
fn fuel_left() -> u64 {
    unsafe { core::ptr::read_volatile(core::ptr::addr_of!(__fuel_remaining)) }
}

/// DESTROY: remove `k` random customers from the solution, returning the stripped routes and the
/// removed customer ids. This is the perturbation — separate code, and its purpose is to make the
/// solution WORSE so that repair+LS have work to do and LAHC has something to decide.
fn destroy_random(
    routes: &[Vec<usize>],
    k: usize,
    rng: &mut SmallRng,
) -> (Vec<Vec<usize>>, Vec<usize>) {
    let mut out: Vec<Vec<usize>> = routes.to_vec();
    let mut removed: Vec<usize> = Vec::with_capacity(k);
    // collect client positions
    let mut idx: Vec<(usize, usize)> = Vec::new();
    for (ri, r) in out.iter().enumerate() {
        if r.len() > 2 {
            for pi in 1..r.len() - 1 {
                idx.push((ri, pi));
            }
        }
    }
    if idx.is_empty() {
        return (out, removed);
    }
    let k = k.min(idx.len());
    // pick k distinct positions (partial Fisher-Yates)
    for i in 0..k {
        let j = rng.gen_range(i..idx.len());
        idx.swap(i, j);
    }
    // remove from the highest position first so earlier indices stay valid
    let mut picked: Vec<(usize, usize)> = idx[..k].to_vec();
    picked.sort_by(|a, b| b.0.cmp(&a.0).then(b.1.cmp(&a.1)));
    for (ri, pi) in picked {
        let c = out[ri].remove(pi);
        removed.push(c);
    }
    out.retain(|r| r.len() > 2);
    (out, removed)
}

/// True when `seq` (depot-terminated) satisfies every customer's time window.
fn tw_feasible(data: &Problem, seq: &[usize]) -> bool {
    let mut t: i32 = 0;
    for w in seq.windows(2) {
        let (a, b) = (w[0], w[1]);
        let arr = (t + data.node_data[a].service_time + data.dm(a, b)).max(data.node_data[b].start_tw);
        if arr > data.node_data[b].end_tw {
            return false;
        }
        t = arr;
    }
    true
}

/// REPAIR: reinsert every removed customer at its cheapest FEASIBLE position (capacity + TW). Deliberately
/// GREEDY and cheap — it must leave work for the local search, otherwise this reintroduces the
/// hgs_epure failure mode where repair and progress are the same mechanism.
/// K nearest neighbours by distance, precomputed once per solve (granular neighbourhood).
fn knn_lists(data: &Problem, k: usize) -> Vec<Vec<usize>> {
    let n = data.nb_nodes;
    let mut out = Vec::with_capacity(n);
    for i in 0..n {
        let mut cand: Vec<(i32, usize)> = (1..n)
            .filter(|&j| j != i)
            .map(|j| (data.dm(i, j), j))
            .collect();
        cand.sort_unstable();
        out.push(cand.into_iter().take(k).map(|(_, j)| j).collect());
    }
    out
}

struct RepairStats {
    calls: u64,
    removed: u64,
    feasible_pos: u64,
    nofeas: u64,
    max_routes: usize,
}

fn repair_greedy(
    data: &Problem,
    routes: &[Vec<usize>],
    removed: &[usize],
    knn: &[Vec<usize>],
    _regret_k: usize,
    stats: &mut RepairStats,
    rng: &mut SmallRng,
) -> Vec<Vec<usize>> {
    // KNOWN-GOOD cheapest-first repair (measured: n3000 n1 quality 107657). The regret-k variant was
    // reverted after three identical EXIT=87 crashes with an empty trace and identical fuel
    // (2613512975) - a deterministic early crash, not a quality regression. Revisit regret-k only
    // with the repair instrumented (per-call customer count + position count), never blind.
    let mut out: Vec<Vec<usize>> = routes.to_vec();
    if out.is_empty() {
        out.push(vec![0, 0]);
    }
    let mut todo: Vec<usize> = removed.to_vec();
    todo.sort_by_key(|&c| data.dm(0, c));
    stats.calls += 1;
    stats.removed += todo.len() as u64;
    stats.max_routes = stats.max_routes.max(out.len());
    for c in todo {
        let mut best: Option<(i64, usize, usize)> = None;
        let mut best_any: (i64, usize, usize) = (i64::MAX, 0, 1);
        let mut feas_here: u64 = 0;
        for (ri, r) in out.iter().enumerate() {
            let load: i32 = r[1..r.len().saturating_sub(1)]
                .iter()
                .map(|&x| data.node_data[x].demand)
                .sum();
            let capa_ok = load + data.node_data[c].demand <= data.max_capacity;
            for pi in 0..r.len().saturating_sub(1) {
                let a = r[pi];
                let b = r[pi + 1];
                if !knn[c].iter().any(|&x| x == a || x == b) {
                    continue;
                }
                let delta = data.dm(a, c) as i64 + data.dm(c, b) as i64 - data.dm(a, b) as i64;
                if delta < best_any.0 {
                    best_any = (delta, ri, pi + 1);
                }
                if !capa_ok {
                    continue;
                }
                let mut seq = r.clone();
                seq.insert(pi + 1, c);
                if tw_feasible(data, &seq) {
                    feas_here += 1;
                    if best.map_or(true, |b| delta < b.0) {
                        best = Some((delta, ri, pi + 1));
                    }
                }
            }
        }
        let _ = rng;
        stats.feasible_pos += feas_here;
        if feas_here == 0 {
            stats.nofeas += 1;
        }
        let (_, ri, pi) = best.unwrap_or(best_any);
        out[ri].insert(pi, c);
    }
    out
}

pub(super) fn solve_ils(
    data: Problem,
    params: Params,
    _hyperparameters: &Option<serde_json::Map<String, serde_json::Value>>,
    save_solution: Option<&dyn Fn(&Solution) -> Result<()>>,
    stopping: Option<Stopping>,
) -> Result<Option<Solution>> {
    let data = Arc::new(data);
    let mut rng = SmallRng::from_seed(data.seed);
    let mut ls = LocalSearch::new(Arc::clone(&data), params);
    let knn = knn_lists(data.as_ref(), params.ils_knn.max(1));
    let mut ph_destroy: u64 = 0;
    let mut ph_repair: u64 = 0;
    let mut ph_ls: u64 = 0;
    let mut ph_eval: u64 = 0;
    let mut ph_total: u64 = 0;
    let mut cand_total: u64 = 0;
    let mut cand_feas: u64 = 0;
    let mut cand_cheaper: u64 = 0;
    let mut rstats = RepairStats {
        calls: 0,
        removed: 0,
        feasible_pos: 0,
        nofeas: 0,
        max_routes: 0,
    };
    let fuel_start = fuel_left();

    // A) constructive start
    let start_routes = Constructive::build_routes(data.as_ref(), &mut rng, true);
    let mut curr_routes = start_routes.clone();
    let mut curr = Individual::new_from_routes(data.as_ref(), &params, start_routes.clone());
    let mut best = curr.clone();
    let start_cost = best.cost;
    if let Some(save) = save_solution {
        let _ = save(&Solution {
            routes: best.routes.clone(),
        });
    }

    // E) LAHC buffer — advances ONCE PER ITERATION (the update-schedule bug that cost this lineage
    //    four builds: writing it per decision makes it track the incumbent and silently degenerates
    //    to strict hill-climbing).
    let l = params.ils_lahc.max(1);
    let mut lah: Vec<i64> = vec![curr.cost; l];
    let mut it: usize = 0;
    let mut it_no_improve: usize = 0;
    let mut uphill_seen: u64 = 0;
    let mut uphill_accepted: u64 = 0;
    let mut accepts: u64 = 0;

    loop {
        if fuel_left() == 0 || it >= params.ils_max_iters {
            break;
        }
        // The Stopping layer is NOT used for the give-up schedule here: its GAIN curve is calibrated
        // to hgs_epure's phase-improvement profile, and against a from-scratch constructive start
        // (270109, already below the give-up quality) it fires at done=0 and the loop never runs
        // (measured twice: iters=0, fuel 1.5e9 of 5e12). The ILS is budget-bound instead - it runs
        // until the fuel or the iteration cap. Whether the early-stop layer can be re-attached to
        // this engine is a separate question to be measured, not assumed.
        if params.ils_use_stopping > 0 {
            if let Some(st) = stopping.as_ref() {
                const PHASE_EQUIV: usize = 200;
                let done = it.saturating_mul(PHASE_EQUIV) / params.ils_max_iters.max(1);
                if st.settled(best.cost, done.min(PHASE_EQUIV), PHASE_EQUIV) {
                    break;
                }
            }
        }

        // C) destroy  ->  D) repair  ->  B) bounded local search
        let t_it = Instant::now();
        let k = params.ils_destroy_k.max(1);
        let t0 = Instant::now();
        let (pert, removed) = destroy_random(&curr_routes, k, &mut rng);
        ph_destroy += t0.elapsed().as_nanos() as u64;
        if removed.is_empty() {
            break;
        }
        let t0 = Instant::now();
        let repaired = repair_greedy(data.as_ref(), &pert, &removed, &knn, params.ils_regret, &mut rstats, &mut rng);
        ph_repair += t0.elapsed().as_nanos() as u64;
        let t0 = Instant::now();
        // Pass an EMPTY inherited mask: run_from_routes resizes its route vector up to , so a
        // mask sized to the incoming routes indexes out of bounds (segfault at local_search.rs:668,
        // len 272 index 272). An empty slice takes the safe  path.
        let cand_routes = ls.run_from_routes(&repaired, &[], params, &mut rng);
        ph_ls += t0.elapsed().as_nanos() as u64;
        let t0 = Instant::now();
        if params.ils_repair_trace > 0 {
            eprintln!(
                "REPAIRTRACE it={} removed={} feasible_pos={} nofeas={} routes_in={} routes_out={}",
                it, rstats.removed, rstats.feasible_pos, rstats.nofeas, curr_routes.len(),
                cand_routes.len()
            );
        }
        let cand = Individual::new_from_routes(data.as_ref(), &params, cand_routes.clone());
        ph_eval += t0.elapsed().as_nanos() as u64;
        ph_total += t_it.elapsed().as_nanos() as u64;

        // E) LAHC acceptance
        let slot = it % l;
        let threshold = lah[slot];
        let uphill = cand.cost > curr.cost;
        let accept = cand.cost < curr.cost || cand.cost < threshold;
        if accept {
            accepts += 1;
            if uphill {
                uphill_accepted += 1;
            }
            curr_routes = cand_routes.clone();
            curr = cand.clone();
        }
        if uphill {
            uphill_seen += 1;
        }
        lah[slot] = curr.cost;

        // monotone best: the only state that is saved/returned. It must be FEASIBLE - the local
        // search optimises the PENALISED cost, so a cheaper-but-infeasible candidate can otherwise be
        // saved over a feasible one (measured: VERIFIER=1 with best=244890).  may wander
        // infeasible (that is the penalty machinery working); what is saved may not.
        let cand_feasible = cand.tw_violation == 0 && cand.load_excess == 0;
        cand_total += 1;
        if cand_feasible {
            cand_feas += 1;
        }
        if cand.cost < best.cost {
            cand_cheaper += 1;
        }
        if cand_feasible && cand.cost < best.cost {
            best = cand.clone();
            it_no_improve = 0;
            if let Some(save) = save_solution {
                let _ = save(&Solution {
                    routes: best.routes.clone(),
                });
            }
        } else {
            it_no_improve += 1;
        }

        // F) restart: perturb hard but keep the monotone best
        if params.ils_restart_after > 0 && it_no_improve > params.ils_restart_after {
            curr_routes = Constructive::build_routes(data.as_ref(), &mut rng, true);
            curr = Individual::new_from_routes(data.as_ref(), &params, curr_routes.clone());
            it_no_improve = 0;
        }

        it += 1;
        if params.lahc_trace > 0 && it % 500 == 0 {
            let spent = fuel_start.saturating_sub(fuel_left());
            eprintln!(
                "ILSTRACE it={} best={} curr={} accepts={} uphill_seen={} uphill_accepted={} spent={}",
                it, best.cost, curr.cost, accepts, uphill_seen, uphill_accepted, spent
            );
        }
    }

    if params.lahc_trace > 0 {
        eprintln!(
            "ILSDONE iters={} best={} accepts={} uphill_seen={} uphill_accepted={}",
            it, best.cost, accepts, uphill_seen, uphill_accepted
        );
    }
    if params.ils_phase_trace > 0 {
        let ms = |n: u64| n as f64 / 1.0e6;
        let other = ph_total.saturating_sub(ph_destroy + ph_repair + ph_ls + ph_eval);
        eprintln!(
            "PHASESUM iters={} destroy_ms={:.0} repair_ms={:.0} ls_ms={:.0} eval_ms={:.0} other_ms={:.0} total_ms={:.0}",
            it, ms(ph_destroy), ms(ph_repair), ms(ph_ls), ms(ph_eval), ms(other), ms(ph_total)
        );
    }
    if params.ils_repair_trace > 0 {
        eprintln!(
            "CANDSUM total={} feasible={} cheaper_than_best={} start_cost={} best_cost={}",
            cand_total, cand_feas, cand_cheaper, start_cost, best.cost
        );
        let c = rstats.calls.max(1);
        eprintln!(
            "REPAIRSUM calls={} avg_removed={:.1} avg_feasible_pos={:.1} nofeas_customers={} max_routes={}",
            rstats.calls,
            rstats.removed as f64 / c as f64,
            rstats.feasible_pos as f64 / c as f64,
            rstats.nofeas,
            rstats.max_routes
        );
    }

    Ok(Some(Solution {
        routes: best.routes,
    }))
}
