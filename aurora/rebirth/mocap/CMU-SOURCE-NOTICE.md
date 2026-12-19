# CMU source data, PROJECT HUMAN · REBIRTH

The data used in this project was obtained from mocap.cs.cmu.edu.
The database was created with funding from NSF EIA-0196217.

- Source and terms: [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/) and [CMU FAQ](https://mocap.cs.cmu.edu/faqs.php). CMU allows incorporation into commercial products but prohibits direct resale of the source data.
- Selection: the exact 137 downloads (8 ASF skeletons, 129 AMC clips) specified in private project commit `64c9faf513eee0ec7a0330f648035f38bc693941`. The raw directory contains official source bytes only, including original newlines, filenames and subject directories. No conversion or retargeting was performed.
- `cmu-source-inventory.json` records individual source URLs, sizes, SHA-256, and checked frame counts. 120 fps is the CMU listing’s sampling rate, not a rate inferred from the AMC headers.
- Retargeting units: use **0.0564444444 meters per stored CMU length/root translation unit** for ASF `:units length 0.45`, as documented in the [CMU format guide](https://mocap.cs.cmu.edu/info.php): divide by 0.45, then convert inches to meters. This corrects the informal scaling note in the request README; no raw values were changed.
- The project marks both formats `-text`; Git checkout won't rewrite their original line endings.
