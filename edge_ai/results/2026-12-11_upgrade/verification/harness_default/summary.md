# Fixed plan vs MPC: PlantSim in-process

- Track: **PlantSim in-process**. Simulator: `PlantSim` from `origin/main` @ `4fa21a3`, files identical to the stack: **True**. Branch head `ff69c81`.
- Keeper: EMULATED outside PlantSim (edge_ai.harness.KeeperEmulation).
- 24 h simulated from 2026-11-16T00:00:00Z (t0 = 1794787200), seed 7, 1 s physics, 5 s windows, decisions (MPC and fixed plan alike) every 300 s of simulated time (contract control.decision_period_s).
- Tariff: **PLACEHOLDER - not a STEG tariff**. Flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Bands: hot T_top 40 degC (soft) to 55 degC (T_max_mpc, HARD: the plan stays under 54.5), cold 6-12 degC (soft).

| Run | Electricity Wh (total) | heater / pump_1 / chiller / pump_2 Wh | Cost, placeholder tariff | Cost, flat tariff | Time in band hot / cold | Largest violation hot / cold (K) | Max T_top degC | Emulated Q_cold Wh (KPI) |
|---|---|---|---|---|---|---|---|---|
| fixed | 5438 | 5184 / 86 / 82 / 86 | 1.088 | 5.438 | 100.0 % / 0.0 % | 0.00 / 7.07 | 54.10 (0 s above) | 3212 |
| mpc | 4446 | 3981 / 86 / 292 / 86 | 0.886 | 4.446 | 100.0 % / 97.7 % | 0.00 / 6.90 | 54.17 (0 s above) | 2475 |
| mpc (priors x1.3) | 4448 | 3983 / 86 / 292 / 86 | 0.886 | 4.448 | 100.0 % / 97.7 % | 0.00 / 6.90 | 54.17 (0 s above) | 2476 |

Pump energies are P_nominal x duty (the contract's estimated `P_pump`); heater and Peltier energies are PlantSim's true integrals. The emulated Q_cold is COP_used x Q_drive as signed by node 2's ESP32: a KPI, not optimised, and not cooling.

## fixed (priors x1)

- Duty mean (min-max): heater_1 0.72 (0.72-0.72), pump_1 0.60 (0.60-0.60), chiller_1 0.20 (0.20-0.20), pump_2 0.60 (0.60-0.60)
- STM32 interlock windows (5 s): {'heater_inhibit': 0, 'chiller_inhibit': 0, 'ksd301_open': 0}
- STM32 modes (5 s windows): {'esp32-01': {'remote': 17280}, 'esp32-02': {'remote': 17280}, 'esp32-03': {'remote': 17280}}
- Decisions 288, failures 0, keeper rejections 0
- MPC solve time: n/a (fixed plan, no solver)
- Safety rules triggered (decisions): {'cutoff_forced_heater_off': 0, 'chiller_gated_step0': 0, 'above_ceiling_heater_off': 0}
- Planned slack used, max K: {}
- Stage 2 final estimates: {'UA_hot': 0.49894155976532156, 'UA_leg': 0.1898193996315641, 'UA_drive': 6.257252704102355, 'eta0': 0.6970631478482436, 'eta_slope': 0.020000490111595066, 'UA_cold_eff': 0.4974299335698661} (updates {'UA_hot': 1328, 'UA_drive': 1328, 'UA_leg': 1328, 'cold': 1328})

## mpc (priors x1)

- Duty mean (min-max): heater_1 0.55 (0.30-0.96), pump_1 0.60 (0.60-0.60), chiller_1 0.72 (0.00-1.00), pump_2 0.60 (0.60-0.60)
- STM32 interlock windows (5 s): {'heater_inhibit': 0, 'chiller_inhibit': 0, 'ksd301_open': 0}
- STM32 modes (5 s windows): {'esp32-01': {'remote': 17280}, 'esp32-02': {'remote': 17280}, 'esp32-03': {'remote': 17280}}
- Decisions 288, failures 0, keeper rejections 0
- MPC solve time (all pump_1 candidates): median 1.67 s, p95 2.75 s, max 3.59 s over 288 decisions
- Safety rules triggered (decisions): {'cutoff_forced_heater_off': 0, 'chiller_gated_step0': 0, 'above_ceiling_heater_off': 0}
- Planned slack used, max K: {'hot_lo': 0.0, 'drive_lo': 0.0, 'cold_hi': 5.586481436909448, 'cold_lo': 0.0}
- Stage 2 final estimates: {'UA_hot': 0.49880064792576445, 'UA_leg': 0.18978037337503556, 'UA_drive': 6.257116705507623, 'eta0': 0.7048421325764263, 'eta_slope': 0.01997337337952065, 'UA_cold_eff': 0.5053519146555218} (updates {'UA_hot': 1320, 'UA_drive': 1320, 'UA_leg': 1320, 'cold': 1325})

## mpc (priors x1.3)

- Duty mean (min-max): heater_1 0.55 (0.30-0.96), pump_1 0.60 (0.60-0.60), chiller_1 0.72 (0.00-1.00), pump_2 0.60 (0.60-0.60)
- STM32 interlock windows (5 s): {'heater_inhibit': 0, 'chiller_inhibit': 0, 'ksd301_open': 0}
- STM32 modes (5 s windows): {'esp32-01': {'remote': 17280}, 'esp32-02': {'remote': 17280}, 'esp32-03': {'remote': 17280}}
- Decisions 288, failures 0, keeper rejections 0
- MPC solve time (all pump_1 candidates): median 1.89 s, p95 2.77 s, max 3.25 s over 288 decisions
- Safety rules triggered (decisions): {'cutoff_forced_heater_off': 0, 'chiller_gated_step0': 0, 'above_ceiling_heater_off': 0}
- Planned slack used, max K: {'hot_lo': 0.0, 'drive_lo': 0.0, 'cold_hi': 5.0316158273388005, 'cold_lo': 0.0}
- Stage 2 final estimates: {'UA_hot': 0.4988093239926645, 'UA_leg': 0.18977359398745594, 'UA_drive': 6.25711464175191, 'eta0': 0.7049143479483537, 'eta_slope': 0.01997695847777774, 'UA_cold_eff': 0.5053852097376984} (updates {'UA_hot': 1321, 'UA_drive': 1321, 'UA_leg': 1321, 'cold': 1325})
