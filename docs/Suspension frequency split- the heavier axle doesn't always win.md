# Suspension frequency split: the heavier axle doesn't always win

**Equal front and rear ride frequencies already account for weight distribution — and for race cars, the lighter (front) axle often gets the higher frequency.** This contradicts the common assumption that the heavier axle should run higher frequency. The physics is unambiguous: since natural frequency f = (1/2π)√(k/m), setting equal frequencies automatically forces the heavier axle to carry a proportionally stiffer spring rate. A 40:60 car at equal frequencies requires rear springs **50% stiffer** than fronts. The real engineering question is not "which axle gets stiffer springs" (answer: always the heavier one) but rather "which axle gets the higher *frequency*" — and this depends on whether you optimize for comfort or lap time.

Professional race engineering sources reveal two distinct schools of thought: the Olley "flat ride" approach (rear frequency 10–20% higher), developed for passenger car comfort, and the race car approach (front frequency equal or slightly higher), which trades pitch damping for faster transient response and better driven-wheel traction. **Your GT7 tool's current +0.8 Hz rear frequency bias for rear-engine RWD is almost certainly too aggressive and may be oriented in the wrong direction for racing applications.**

---

## The Olley flat ride criterion: a comfort solution, not a racing one

Maurice Olley's seminal 1930s–1940s research at General Motors established two conditions for minimizing pitch oscillation over bumps. The first requires the pitch radius of gyration to satisfy r² = a₁ × a₂ (the product of CG-to-axle distances). The second — and more relevant here — states that **the rear suspension should have approximately 20% higher spring rate than the front**, which translates to roughly **10–20% higher rear natural frequency**.

The physical mechanism is straightforward: front wheels encounter a bump first, and by the time the rear wheels hit the same bump, the front suspension is already oscillating. If the rear responds faster (higher frequency), it "catches up" to the front, converting uncomfortable pitch oscillation into more tolerable heave. Thomas Gillespie's *Fundamentals of Vehicle Dynamics* (SAE R-114) formalizes this as one of Olley's four ride rules: "If the front-rear weight distribution is approximately equal, the front suspension should have a 30% lower ride rate than the rear."

Allan Staniforth's *Competition Car Suspension* (Haynes, 3rd edition) endorses this directly: "The front frequency needs to be about 10% lower than the rear... to avoid pitching movement caused by the front wheels rising over a bump first." Dennis Grant's *Autocross to Win* provides specific numbers: **front 2.2 Hz, rear 2.5 Hz** (rear approximately 14% higher), calling this a pragmatic "magic number."

However, every source that discusses flat ride acknowledges a critical limitation. The flat ride condition only produces zero pitch at **one specific vehicle speed** for a given wheelbase and suspension setup. Academic analysis by Marzbani et al. (2012, *Nonlinear Engineering*) proved analytically that "for any vehicle there will only be one certain velocity... which the flat ride will happen at." At other speeds, the pitch reduction is partial at best. This speed-dependency weakens the universality of the flat ride criterion, particularly for race cars operating across wide speed ranges.

---

## Why race engineers often flip the script

OptimumG's Tech Tip on Springs & Dampers (Matt Giaraffa) provides the clearest professional articulation of why race cars depart from flat ride. The document states explicitly: "The above theory was originally developed for passenger cars, where comfort takes priority over performance, which leads to low damping ratios, and minimum pitching over bumps. **Racecars in general run higher damping ratios**, and have a much smaller concern for comfort, leading to some racecars using **higher front ride frequencies**."

Three specific benefits of higher front frequency in race cars are identified:

- **Faster transient response at corner entry.** A stiffer front end responds more quickly to steering input, giving the driver sharper initial turn-in — critical for lap time.
- **Better aerodynamic platform control.** Front ride height sensitivity to pitch is typically more significant than rear, so limiting front ride height variation preserves downforce consistency.
- **Improved rear-wheel traction for RWD on corner exit.** A relatively softer rear keeps the driven wheels more compliant over surface irregularities during power application, maintaining contact patch loading.

The key enabler is damping ratio. Passenger cars run damping ratios around **0.2–0.3** of critical, where underdamped oscillation makes pitch control essential for comfort. Race cars run **0.5–0.7** or higher, which suppresses oscillation so aggressively that the flat ride frequency split becomes largely unnecessary. OptimumG explicitly states: "The higher damping ratios will reduce the amount of oscillation resultant from road bumps, in return reducing the need for a flat ride."

A Formula SAE paper (Pejsa et al., citing Milliken & Milliken 1995) confirms this for low-downforce racing: initial frequency choices were **front 2.1 Hz, rear 1.9 Hz** — front ~10% higher. Suspension Secrets, a professional motorsport engineering resource, states for front-engine RWD race cars: "From experience and motorsport data we know that the **front natural frequency is usually higher than that of the rear**." For FWD, they reverse it: "If you have a front wheel drive car then your rear natural frequency should be higher than your front."

---

## Equal frequency is the true neutral baseline

The most important mathematical insight, confirmed across all sources, is that **equal front and rear frequencies produce a roll stiffness distribution that exactly matches the static weight distribution**. This deserves careful explanation because it is the foundation for everything else.

Starting from f = (1/2π)√(K_w/m), setting f_front = f_rear requires K_w_front/m_front = K_w_rear/m_rear, which means K_w_rear = K_w_front × (m_rear/m_front). For a 40:60 car, the rear wheel rate must be exactly **1.5× the front**. Since roll stiffness from springs is proportional to wheel rate (for equal track widths), the roll stiffness distribution becomes K_φ_front/(K_φ_front + K_φ_rear) = 1/(1 + 1.5) = **40% front** — precisely matching the weight distribution.

This matters because the elastic component of lateral load transfer distribution (LLTD) is governed by the *ratio* of front-to-total roll stiffness, not by absolute stiffness values. As Racing Car Dynamics explains: "Lateral load transfer in one axle will change with the proportion of the roll stiffnesses on that axle, not the roll stiffnesses themselves." When RCD matches weight distribution, neither axle is disproportionately loaded in cornering — a neutral handling baseline.

**DRTuned Racing** captures this elegantly: "This is why frequency is much more valuable than spring rate: it provides a relatively similar 'feel' for different corner masses. If we want the front and rear to behave the same, we will run similar frequencies in the front and rear." Their working recommendation for non-aero cars: "Without any downforce, we run near identical frequencies in the front and rear of the car to keep the car balanced."

---

## Roll couple distribution is what you're actually tuning

When you change the frequency split, you are implicitly shifting the roll couple distribution (RCD) away from the weight distribution baseline. OptimumG calls the front RCD percentage the **"Magic Number"** (Milliken calls it "Total Lateral Load Transfer Distribution"). OptimumG's baseline recommendation is striking in its simplicity: **"As a baseline, use 5% higher Magic Number than the static front weight distribution."**

For a 40:60 car, this means targeting **45% front RCD** — the front axle should carry 5 percentage points more roll stiffness than its weight share. This front-biased RCD produces mild understeer by increasing lateral load transfer at the front relative to the rear, which reduces front grip slightly (due to tire load sensitivity) while preserving rear grip. For RWD cars, this protects traction; for safety, it ensures the car pushes before it spins.

The math connecting frequency split to RCD is direct. If you increase front frequency by 10% relative to equal (e.g., 2.2 Hz front / 2.0 Hz rear on a 40:60 car), the front roll stiffness from springs increases by 1.21× relative to equal-frequency baseline (since roll stiffness scales with frequency squared), shifting the RCD front percentage from 40% toward approximately **44–46%** — right in OptimumG's recommended range.

However, **anti-roll bars (ARBs) are the preferred tool for fine-tuning RCD** because they affect roll stiffness without changing ride frequency. Springs determine both ride and roll behavior simultaneously; ARBs add roll stiffness independently. OptimumG's methodology is: choose frequencies for ride quality and transient response, then adjust ARBs to achieve the target Magic Number. In a game like GT7, where both spring rates and ARBs are adjustable, this distinction matters: springs should be set for appropriate ride frequency, and ARBs should handle the balance tuning.

---

## Real-world data confirms the theory

Porsche 911 data provides the most relevant real-world test case for rear-engine cars. Stock 991 GT3 spring rates run **45 N/mm front, 120 N/mm rear** — a 2.67:1 ratio. With approximately 38:62 weight distribution, this yields a rear frequency roughly **28% higher** than the front. But this is a road-legal car with comfort considerations. Track-oriented setups tell a different story: aftermarket recommendations converge around **100/160 N/mm** (1.6:1 ratio), which for a 38:62 car gives a rear frequency only about **1–5% higher** than the front — essentially equal frequencies.

Real GT-1 race car data from Eng-Tips forums shows the opposite extreme: **324 lb/in front, 104 lb/in rear** wheel rates with **69% front RCD** and frequencies of approximately **2.05 Hz front, 1.38 Hz rear**. This high-power RWD car runs dramatically higher front frequency to maximize rear traction.

The McLaren F1 road car, with 42:58 weight distribution, runs **1.43 Hz front, 1.80 Hz rear** — rear 26% higher — which reflects its comfort-oriented design despite mid-engine layout. In contrast, DRTuned's time attack Saab runs equal 2.0 Hz front and rear without aero, shifting to 2.5/3.0 Hz (front/rear) with aerodynamic downforce that loads the rear more heavily.

| Configuration | Frequency Strategy | Front/Rear Hz | Context |
|---|---|---|---|
| Olley flat ride | Rear 10–20% higher | e.g., 2.0 / 2.3 | Comfort-optimized |
| Non-aero race car (RWD) | Equal or front slightly higher | e.g., 2.0 / 2.0 or 2.1 / 2.0 | Balanced grip, good transient |
| High-power RWD race car | Front significantly higher | e.g., 2.05 / 1.38 | Maximum rear traction |
| Aero car | Dictated by downforce distribution | Varies | Springs support aero loads |
| FWD race car | Rear higher | e.g., 2.0 / 2.5 | Protects front driven wheels |

---

## What this means for your GT7 suspension tool

The current approach of assigning a **+0.8 Hz rear frequency bias** for rear-engine RWD is problematic on multiple levels. Consider a baseline frequency of 2.0 Hz: a +0.8 Hz rear bias yields 2.0 Hz front / 2.8 Hz rear, making the rear frequency 40% higher. For a 40:60 car, this produces rear springs approximately **2.94× stiffer** than fronts (since k_rear/k_front = (f_rear/f_front)² × (m_rear/m_front) = 1.96 × 1.5). The resulting roll stiffness distribution would be approximately **34% front / 66% rear** — pushing RCD significantly below the weight distribution, which creates strong oversteer tendency. This contradicts every professional source's recommendation for RWD race car setup.

The correct physics-based approach for the tool should follow this logic:

**Step 1: Start with equal frequencies as the neutral baseline.** This automatically scales spring rates to weight distribution and produces RCD matching weight distribution. This is the single most important correction — equal frequency is the "zero" from which all tuning adjustments should be measured.

**Step 2: Apply small frequency biases based on drivetrain type for racing applications.** For RWD (any engine position), a slight front frequency bias of **+0.1 to +0.3 Hz** improves transient response and protects rear traction. For FWD, a slight rear frequency bias of the same magnitude protects front traction. For AWD, near-equal frequencies are appropriate.

**Step 3: The ARB split, not the frequency split, should be the primary balance tuning mechanism.** Following OptimumG's Magic Number guidance, target front RCD% ≈ front weight% + 3–5%. Anti-roll bars allow this without distorting ride characteristics.

The frequency bias should **not** scale with the degree of weight asymmetry, because frequency already normalizes for mass. A 40:60 car at equal frequencies already has 50% stiffer rear springs — the weight distribution is already "baked in." Adding further rear-biased frequency on top of this double-counts the weight effect.

## Conclusion

The professional consensus is clearer than it first appears, once you separate the two historical contexts. The Olley flat ride criterion (rear frequency higher) solves a comfort problem irrelevant to racing with proper damping. For race cars — and by extension, racing simulations — the dominant approach is **equal or slightly front-biased frequency**, with balance fine-tuned through anti-roll bar distribution. The key insight is that frequency already normalizes spring rate by mass, making equal frequency the true neutral starting point. Your tool should be revised to use equal frequency as the baseline, with small drivetrain-dependent offsets (front-biased for RWD, rear-biased for FWD) measured in tenths of Hz rather than the current 0.8 Hz rear bias.