# Three-owner road profile solver

The starting revision is `7e3ca434a9475495bc6eb75a1f30f2982b950795`. The original fitter removed a reversed dataclass by identity after replacing its endpoints, chose a lexicographically early row even inside a path, appended unrelated rows at gaps and discarded their first points. Its two grade passes could move the second endpoint. It had no node identity shared across ways, no differential bound and no interior-vertex encoding test.

## Graph and profile contract

- Decode native two-vertex rows in metres and retain the original owner, row, source orientation and DEM offsets. Use the Atlas road tag lookup in `load_segments(tile, streets, tags_by_way)`. Keys can be `w…` or `osm:w…`. Without tags this compatibility API assumes ground, layer 0. Use an audited tag map before a pilot run.
- Node candidates must have the same structure and layer. The default 0.25 m horizontal tolerance uses complete-link membership to prevent transitive jumps. A layer change or deck approach needs an independently verified transition. A crossing in plan alone creates no junction. Coordinates remain unchanged even at near joins.
- `way_chains` consumes each edge exactly once, starting at non-degree-two vertices and then traversing rings. `fit_profile` rejects multiple paths. `fit_network` fits all ways simultaneously and returns profiles keyed by original (owner, row). Network paths traverse degree-two way changes and stop at branches. A ring closes with equal value and tangent. Branches use horizontal end tangents.
- `fit_profile` fixes open endpoints at DEM plus authored offset by default. Network ends are adjustable by default because the edge of a partial extract may be arbitrary. Set `anchor_ends=True` for hard degree-one constraints. Infeasible constraints raise an error. There is no silent relaxation. Anchoring a cropped graph does not reconstruct unseen neighbours.
- For each path of length L between junctions the absolute height difference is bounded by the smaller of (gL/1.5) and (kL²/6). This guarantees a feasible cubic with flat end tangents. An isolated open chain may start from an affine grade up to g. Two multi-source shortest-path passes form symmetric Lipschitz envelopes of the node heights. Hard anchors supply a second pair of envelopes. Junctions use one resulting design elevation for all incident rows.
- Six distance-weighted diffusion passes smooth the DEM target. Project toward it from the feasible baseline. Then perform local least-squares corrections on progressively smaller intervals, with zero displacement and tangent at both support ends. Between stations, use `RoadProfile.height_at` or cubic Hermite interpolation of `design_m` with signed `grade` in metres per horizontal metre. The quadratic grade control ordinates on an interval of length d are (g₀, 3Δh/d−g₀−g₁, g₁). Bounding these controls bounds the whole derivative. Its derivative is linear, so checking both endpoint values bounds vertical grade change. Tolerances of 0.08 and 0.004/m are experimental. Curvature refers to the second derivative in station coordinates. The spline is C¹, with bounded one-sided second derivatives. It does not enforce C² continuity or a design-speed standard.
- Unmeasured decks and passages remain unverified, including their required clearances. Source tags classify them but do not provide elevations. Do not apply their DEM proposals as surveyed heights. A combined graph including neighbouring owner rows is necessary for crossing-boundary fitting. Never infer cross-tile continuity from an isolated tile.

## Native representation

The signed preview Worker function `Z2` assigns the wire property `y` to a local variable named `n`. [The probe](road-fix.json) exercises the actual decoder on row zero of each pilot owner. It confirms that `y` applies, `n` alone is ignored and incorrect source hashes or vertex counts do not apply. The legacy proposal alias `n` remains for compatibility with old research reports. Use only `y` for a wire payload. The sequence is row, FNV row hash, point count, then one decimetre value per existing vertex. The terrain-relative interpretation in the solver assumes the full-elevation branch. The probe checks row decoding only.

At 10 m target spacing with at least two intervals per row, fitting the three owners together gives 649 profiles. Peak analytic grade and absolute grade change are 0.08 and 0.004/m within 2e−15. For each two-vertex row `build_profile_sidecars` compares the desired offsets to a straight interpolation of the rounded two endpoint offsets. Results quantify a representational gap. They do not measure rendered mesh or wheel contact.

|Owner|Interior samples discarded|Maximum absolute offset error, m|Unverified structural rows|
|---|---:|---:|---:|
|府城 −4_3|401|4.857|3|
|海甸 −6_−4|1,812|7.234|11|
|世纪大桥周边 −8_−3|1,145|6.221|10|

A two-point payload cannot encode the internal stations, tangent field, shoulders, grading mask or physical contact. The proposal never auto-mounts. Use the spline and a common lateral scope in the consumer. Quantization alone can introduce 5 cm at each endpoint. Keep raw hashes aligned and preflight paired seams on both sides of a tile.

## Reproduction

From the repository root with Python 3.9+ and Node, the decoder test uses the local authorized package and never writes into it.

```sh
python3 -B -m unittest genesis.test_road_geometry
python3 -B -m genesis.test_road_fix "$HOME/Downloads/Hainan-8815-Preview.CQyzXr"
```

For the numerical comparison, use the same pinned delivery, Atlas tags and terrain function as [the three-owner profile run](../experiments/compare_profiles.py). The `loss` dictionary is computed per owner by passing those rows, the network results and a mapping from (owner, row) to the corresponding untouched native row into `build_profile_sidecars`. Terrain cut/fill is a design delta. The independent Worker and gameplay checks remain necessary.
