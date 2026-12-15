import statistics as st

# nonce, ref500k, ref2M(shipped), ref5M   -- 10k track, same fuel cap
rows = [(1,277307,278316,278972),(2,293924,298215,299210),(3,308192,308652,307987),
        (4,277376,276111,276322),(5,272242,273948,274279),(6,285280,285227,282510)]

a=[r[1] for r in rows]; b=[r[2] for r in rows]; c=[r[3] for r in rows]

def rep(n,xs):
    m=st.mean(xs)
    print(f"{n:6s} bundle-mean={m:9.1f}   floor={min(xs):7d}")
    return m,min(xs)

print("=== THE SCORED UNIT (bundle mean over 6 nonces) ===")
ma,fa = rep("500k", a)
mb,fb = rep("2M",   b)
mc,fc = rep("5M",   c)
print()
print(f"2M - 500k : mean {mb-ma:+9.1f}   floor {fb-fa:+d}")
print(f"5M - 2M   : mean {mc-mb:+9.1f}   floor {fc-fb:+d}")
print()
d=[r[2]-r[1] for r in rows]
print("per-nonce 2M vs 500k:", " ".join(f"{x:+d}" for x in d),
      f"  wins {sum(1 for x in d if x>0)}/6 losses {sum(1 for x in d if x<0)}")
e=[r[3]-r[2] for r in rows]
print("per-nonce 5M vs 2M  :", " ".join(f"{x:+d}" for x in e),
      f"  wins {sum(1 for x in e if x>0)}/6 losses {sum(1 for x in e if x<0)}")
