# Reusable hybrid film rendering pipeline

Software module for deterministic shot rendering, encoding, resuming and collection.
The public CI workflow tests the software using three short synthetic fixtures, not real movie assets.
Do not commit credentials, private footage, private manifests, third-party restricted assets or production audio to this public repository.

## Local or authorized dedicated compute

Requires Python 3.10+, FFmpeg/ffprobe and Blender for actual .blend shots. Supply a trusted prepared scene, an approved audio master, and a contiguous shot manifest using examples/production.template.json. Check current CPU and RAM; benchmark representative shots before choosing worker count. Test mode does not create genuine 3D.

```sh
cd film_pipeline
python3 pipeline.py benchmark examples/smoke.json --out benchmark --workers 2 --threads 1 --allow-test
python3 pipeline.py run /trusted/private/project/manifest.json --out /trusted/private/project/output --workers 2 --threads 1
```

For distributed compute, run distributed.py plan with a trusted manifest, then one worker command per shot on an authorized machine with identical software/assets. Transfer its validated shot MP4 and JSON receipt together into an artifact folder named shot-SHOT_ID. The collector verifies the set, frame counts, formats and checksums before assembling and mixing the audio master. Blender scenes must be trusted, with packed or declared dependencies and baked simulations. Keep output private. The software does not generate creative assets, narration or rigs, or certify visual quality and licensing. Creative preview approval remains mandatory when requested. Public Actions is used only for legitimate software development/testing in accordance with GitHub terms; actual movie workloads require appropriate authorized compute.
