# Pitch summary: the AI since 5 Dec (one screen)

All of it is SIMULATED (PlantSim, design rig, 10 seeds per scenario). None of it is rig data.

**Three bullets**

1. **We measured our own claim.**
   - The pitch's −21 % reproduces on 10 seeds: −20.9 %, every seed between −21.0 % and −20.8 %.
   - Against the firmware's own thermostat, the system without AI, it is −16.5 %.
   - The bands are kept 100 % of the time.
2. **We found and fixed a bug in our model.**
   - The drive-exchanger estimate ignored the exchanger law, so every plan was 0.16 K off.
   - Fixed: the model's 1 h error goes from 0.74 K to 0.01 K, and the Kalman filter is now
     statistically consistent (NIS/dof 0.07 → 0.75).
   - Estimation error drops in all 7 scenarios.
3. **A right model made a safety margin redundant.**
   - The margin only absorbed that bug, so we removed it.
   - Net of the fix, on the design rig the upgrade uses 0.5 % less energy than the pitch on every
     seed (1.1 % under fouling), with 0 Peltier cuts and the same time in band.
   - On today's prototype contract the energy gain is about 0 (1.1 % under fouling); there the
     gain is the model.
   - New, opt-in: a descaling alarm (5.5 h after a 15 % drop, 0 false alarms in 1,440 h) and
     a live plan-vs-actual check.

**Presenter sentence:** "Since the pitch we tested our own number on 10 simulated days per
scenario, found a bias in our model and fixed it. Every number on this slide comes from a saved
run you can replay. It is simulated; the rig is next."

**The three toughest jury questions**

1. **"It's all simulation. Why believe −21 % on real hardware?"**
   - We don't claim it for the rig. The simulator shares the planner's model family, so it
     flatters us.
   - What we can show:
     - The saving is structural: the MPC runs the tank cooler and stays in band. A flat tariff
       gives the same −21 %, so it is not tariff shaping.
     - It holds under ±5 K ambient, double noise, 30 % wrong priors and fouling (−8.6 % to
       −31 % vs the fixed plan).
   - What the rig needs first: the live plan-vs-actual check, built for exactly that.
2. **"−21 % against a fixed plan you chose: isn't the baseline rigged?"**
   - Partly, yes. The fixed plan is a hand-set demo plan. That is why we quote −16.5 %
     (−16.9 % with the upgrade) against the firmware's own thermostat, at the same comfort.
   - On today's prototype contract (17 W Peltier) only the MPC keeps the cold tank in band
     at all: 97.9 % against 0 %.
3. **"The upgrade gives only 0.5 % more. Was it worth it?"**
   - In energy, it is small, and we say so: −0.5 % on the design rig, about 0 on the
     prototype (−1.1 % under fouling on both).
   - The point is the model. Before, the plan was wrong by 0.16 K at every step and the
     filter's confidence was off by an order of magnitude. That bias was silently eating a
     safety margin.
   - Now the error is 0.01 K, the margin is a decision instead of an accident, and the 10 seeds
     agree to within 0.03 %.
   - The defaults stay as pitched until the rig confirms the model.

**If asked "Where is the neural network?"**

- The planner is model-based on purpose: a Kalman filter, online parameter estimation and the
  MPC. Every number it produces can be explained.
- A GRU forecaster trains on the laptop GPU in 2 s.
  - On simulator data it forecasts the tanks with about a fifth of persistence's error.
  - It stays out of the loop until it is trained on rig telemetry.
- We also tried an MPC terminal cost. It changed nothing over 70 simulated days, so we did not
  keep it.
