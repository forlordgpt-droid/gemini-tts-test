#!/usr/bin/env python3
"""Fetch only the pinned MIT-licensed Rocketbox avatar for the software regression fixture."""
import hashlib, pathlib, urllib.request, json
root=pathlib.Path("human_fixture/assets")
root.mkdir(parents=True,exist_ok=True)
commit="0943055db6ec570bcef9f2c8b41c9e5467c808f9"
base=f"https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/{commit}/"
directory="Assets/Avatars/Adults/Male_Adult_04/"
files={
"Export/Male_Adult_04_facial.fbx":"b7ae8752928b9491ea63ead62e0bd4d9b2bc519a",
"Textures/m006_body_color.tga":"eb98a1056b856d117f54145abef183c93721b8a7",
"Textures/m006_body_normal.tga":"4b9f8db2edbbf6ebb61d3b88b49085ecd1cd0aa7",
"Textures/m006_body_specular.tga":"172d970935d72dabce9071961f7890b37f50a044",
"Textures/m006_head_color.tga":"b8d9af1e5337c9a5ed8969395e73f8fdd6abdda6",
"Textures/m006_head_normal.tga":"ea4f35b0aa2f2326d4a82eff022627f50ce1ff4a",
"Textures/m006_head_specular.tga":"2e08c0dcc2f80cc0ad0f6684f846b0e68eb7059c",
"Textures/m006_opacity_color.tga":"dca7411aadf0ba5b62ab314981591fad88dbf1b0"}
from concurrent.futures import ThreadPoolExecutor
def fetch(entry):
    name,sha=entry
    target=root/name; target.parent.mkdir(parents=True,exist_ok=True)
    url=base+directory+name
    data=urllib.request.urlopen(url,timeout=90).read()
    actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    assert actual==sha,(name,actual,sha)
    target.write_bytes(data)
    return {"path":str(target),"url":url,"git_blob_sha":sha,"bytes":len(data)}
with ThreadPoolExecutor(max_workers=3) as pool: evidence=list(pool.map(fetch,files.items()))
(root/"LICENSE.md").write_bytes(urllib.request.urlopen(base+"LICENSE.md",timeout=30).read())
assert "MIT License" in (root/"LICENSE.md").read_text()
(root/"asset_manifest.json").write_text(json.dumps({"source":"Microsoft Rocketbox","commit":commit,"license":"MIT","copyright":"Copyright (c) 2020 Microsoft","license_url":base+"LICENSE.md","files":evidence},indent=2))
print(json.dumps(evidence,indent=2))
