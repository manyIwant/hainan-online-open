# Calibration table - line E2 Poly Haven materials (near LOD)

"Sampled" = baseColorFactor x mean of the decoded base-colour texture, read back from the written GLB. It is a texture-space mean,
not a measurement of the real building and not a render measurement. No photo could be opened in this cloud: every target is either an
evidence colour word/pattern (sources listed) with an inferred value, or an inherited Dot R4 value. Nothing here is measured.

| landmark | material | Poly Haven | target (sRGB) | kind | before (sampled) | after (sampled) | tint = baseColorFactor (linear) | normal | roughness |
|---|---|---|---|---|---|---|---|---|---|
| Century Bridge | asphalt | asphalt_track | #545657 | inferred | fixed #45484a | #545657 | (0.117, 0.122, 0.125) | 0.35 | 0.92 |
| Century Bridge | concrete_grey | rough_concrete | #a2a19a | inferred | fixed #a2a19a | #a2a19a | (0.452, 0.445, 0.404) | 0.3 | 0.88 |
| Century Bridge | mast | rough_concrete | #bfc4c4 | evidence+inferred | fixed #b6bab7 | #bfc4c4 | (0.651, 0.690, 0.690) | 0.14 | 0.78 |
| Century Bridge | mast_recess | rough_concrete | #abafaf | inferred | fixed #9ea4a3 | #abafaf | (0.508, 0.538, 0.538) | 0.14 | 0.8 |
| Sky Mountain | Ivory__CC0_shell | concrete_wall_009 | #dcdad3 | inferred | fixed #e8e6e1 | #dcdad3 | (0.792, 0.775, 0.723) | 0.5 | 0.82 |
| Sky Mountain | Soffit__CC0_shell | concrete_wall_009 | #d2cec4 | inferred | fixed #dedad0 | #d2cec4 | (0.713, 0.683, 0.607) | 0.5 | 0.82 |
| Sky Mountain | Porcelain__CC0_shell | concrete_wall_009 | #ebe8e0 | evidence(colour word)+inferred(value) | fixed #f8f5ee | #ebe8e0 | (0.919, 0.892, 0.824) | 0.5 | 0.82 |
| Sky Mountain | Paving__CC0_floor | smooth_concrete_floor | #d8d6cb | inferred | fixed #d8d6cb | #d8d6cb | (0.863, 0.838, 0.750) | 0.35 | 0.62 |
| Clock Tower | gray4 | granite_tile_03 | #706d67 | evidence pattern + inferred value | fixed #706d67 | #706d67 | (0.203, 0.191, 0.170) | 0.45 | 0.86 |
| Clock Tower | gray2 | granite_tile_03 | #656460 | evidence pattern + inferred value | fixed #656460 | #656460 | (0.163, 0.159, 0.146) | 0.45 | 0.86 |
| Clock Tower | gray1 | granite_tile_03 | #5c5a57 | evidence pattern + inferred value | fixed #5c5a57 | #5c5a57 | (0.134, 0.128, 0.119) | 0.45 | 0.86 |
| Clock Tower | gray3 | granite_tile_03 | #686765 | evidence pattern + inferred value | fixed #686765 | #686765 | (0.173, 0.170, 0.163) | 0.45 | 0.86 |
| Clock Tower | stripe2 | granite_tile_03 | #91908a | evidence pattern + inferred value | fixed #91908a | #91908a | (0.353, 0.348, 0.317) | 0.45 | 0.86 |
| Clock Tower | stripe1 | granite_tile_03 | #94928c | evidence pattern + inferred value | fixed #94928c | #94928c | (0.369, 0.358, 0.327) | 0.45 | 0.86 |
| Clock Tower | warm2 | granite_tile_03 | #a69a80 | evidence pattern + inferred value | fixed #a69a80 | #a69a80 | (0.475, 0.403, 0.269) | 0.45 | 0.86 |
| Clock Tower | warm1 | granite_tile_03 | #9a8b73 | evidence pattern + inferred value | fixed #9a8b73 | #9a8b73 | (0.403, 0.322, 0.214) | 0.45 | 0.86 |
| Clock Tower | warm4 | granite_tile_03 | #ad9f87 | evidence pattern + inferred value | fixed #ad9f87 | #ad9f87 | (0.521, 0.432, 0.302) | 0.45 | 0.86 |
| Clock Tower | warm3 | granite_tile_03 | #a1927b | evidence pattern + inferred value | fixed #a1927b | #a1927b | (0.444, 0.358, 0.247) | 0.45 | 0.86 |
| Clock Tower | brick (tile facing) | red_brick (normal/rough only) | #98523d (facts.json clock.structureAndFacing vsDotModel note, Dot R4 brick + light joints) | evidence colour kept as built | R4 map face mean #874b39 | #874b39 (unchanged) | none (R4 facing-brick map, factor 1) | 0.9 | 0.7 face / 0.95 joint |

## Why each value

- **Century Bridge / asphalt**: aged dense asphalt albedo ~0.08-0.12 linear (typical pavement literature range; no Haikou measurement). R4/R5/fixed used 0.06-0.07 (fresh black); the deck carries heavy traffic in strong sun, so a slightly greyer aged value. Lane markings are a separate untextured material (lane_mark) and stay as built. Evidence: none specific (inferred).
- **Century Bridge / concrete_grey**: Unpainted weathered girder/pier/plinth concrete. Value = R4/fixed effective albedo (Dot R4 choice, inferred), unchanged; only grain, pores and roughness added. Rougher and stronger relief than the painted towers. Evidence: facts.json bridge.structureType (concrete edge girders, piers).
- **Century Bridge / mast**: Evidence says painted, cool light grey-white towers (stated, not a measured colour). Dot R4/R5 near-white (#dae0df eff.) lost contrast against the hazy horizon (landmarks/NOTES.md); FIX-B1 dropped to #b6bab7 eff. The value here sits between: light, slightly cool grey typical of a weathered coastal paint film (albedo ~0.53 linear, inferred). Low normal strength and lower roughness because a paint film fills the concrete pores. Evidence: realism/bridge/evidence-r4.json: 2019 coating report "两座钻石主塔混凝土外立面重新涂装 ... 清冷浅灰白、非实测色票"; evidence-r4.json: 2024 Sina/南海网 aerial "双白塔、浅色外漆"; facts.json bridge.structureType (prestressed concrete).
- **Century Bridge / mast_recess**: Same paint as the mast; kept 22 % darker like R4/FIX-B1 (0.73 ratio) to read the long vertical groove in flat light (inferred). Evidence: evidence-r4.json 2023 海口日报: "长竖向凹槽".
- **Sky Mountain / Ivory__CC0_shell**: Inner walking band: R4 ratio to Porcelain kept per channel (Dot R4 design choice). Evidence: none specific (inferred).
- **Sky Mountain / Soffit__CC0_shell**: Underside of the shell: R4 ratio to Porcelain kept per channel (Dot R4 design choice). Evidence: none specific (inferred).
- **Sky Mountain / Porcelain__CC0_shell**: Evidence states a white thin concrete shell. R4/R5 effective albedo ~0.92 linear is paper-white; weathered white concrete/coating is ~0.75-0.85 (inferred typical range), so 0.82 linear keeps it clearly the whitest thing in frame without clipping in sun. Evidence: facts.json sky.structure: 异型双曲面薄壳混凝土（清水混凝土），白色 (stated); realism/evidence/02-天空之山.md: 白色薄壳深挑.
- **Sky Mountain / Paving__CC0_floor**: No evidence for the interior floor colour: keep Dot R4 Paving tone (her R5 floor kept it too) and only add smooth-concrete grain and a sealed-floor roughness; brown scan colour removed. Evidence: Dot library PLAN intent: 只给玻璃以内，保留外露广场.
- **Clock Tower / gray4**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / gray2**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / gray1**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / gray3**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / stripe2**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / stripe1**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / warm2**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / warm1**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / warm4**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / warm3**: R4 band colour kept as the mean (Dot R4 values from 2026 photo notes); flamed-granite speckle and roughness added; warm edges get weaker speckle (inferred). Evidence: realism/evidence/03-海口钟楼.md C007: 灰/浅灰线性铺地及入口路缘; Dot library PLAN: 钟楼深浅灰铺带与窄暖边.
- **Clock Tower / brick (tile facing)**: Ceramic facing tile, not clay brick: tile-grid joints from the model, flattened brick-face micro relief, matte-ceramic roughness (inferred values). R4 tile-face mean is a little darker than the #98523d quoted for Dot R4 in facts.json (where that value came from is not in git); left unchanged and flagged. Evidence: facts.json clock.structureAndFacing: 外墙仿红砖瓷片贴面 (DOT-SKC, CL-TOUR); realism/evidence/03-海口钟楼.md C007/C008: 暖红面砖/浅色勾缝; fixed/clock/FIXES.md FIX-C1 brick-red finials/balusters.
