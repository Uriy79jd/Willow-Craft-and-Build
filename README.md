# Life in a Dream (life sim)

An original cozy life sim with a warm, hand-painted look, built in Godot 4 for iPhone.
This branch holds only the life sim; Willow lives on `main`.

- `godot/` – the Godot project (open `godot/project.godot`)
- `tools/` – Blender scripts that build Juniper and the room and export them to `godot/assets/`
- `art/` – textures and MakeHuman CC0 base-body data used by those scripts
- `renders/` – preview pictures

Every push to `life-sim` builds an unsigned `.ipa` in GitHub Actions
(artifact **LifeInADream-unsigned-ipa**). Install it with AltStore or Sideloadly.

## Playing

Tap the floor to walk, tap furniture for things to do, drag to turn the camera,
pinch to zoom, two fingers to slide. Keep Juniper's hunger, energy, comfort and fun up.
