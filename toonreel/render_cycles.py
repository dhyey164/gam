"""Final renders on the owner's PC (standing order, Dec 21 2026): every video ships as a Cycles .blend.

    cycles_settings(scene)            # Cycles, GPU, persistent data, 20 s per frame, denoised, lean bounces
    save_owner_blend(scene, path)     # full size, PNG frames into //<name>_frames/ next to the .blend, compressed

The scene must be relit for Cycles first (it bounces light for real): drop EEVEE's fake fills/bounce lights and
bring practicals and emissive bulbs down until the mood matches the approved EEVEE stills (see scenes/h1_final.py
CYCLES_LIGHT / CYCLES_EMIT)."""
import os

import bpy

SECONDS = 20.0          # per-frame sampling budget on the owner's GPU


def cycles_settings(scene, samples=128, seconds=SECONDS, device="GPU"):
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device = device
    c.samples = samples                  # an upper bound: the time limit usually ends sampling first
    c.time_limit = seconds
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.04
    c.adaptive_min_samples = 16
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    if hasattr(c, "denoising_use_gpu"):
        c.denoising_use_gpu = True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 2
    c.transmission_bounces, c.volume_bounces, c.transparent_max_bounces = 4, 0, 8
    c.volume_step_rate = 6.0
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 1.0
    scene.render.use_persistent_data = True     # the set is synced once, not every frame


def save_owner_blend(scene, path, frames_dir=None):
    name = os.path.splitext(os.path.basename(path))[0]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = f"//{frames_dir or name + '_frames'}/"
    scene.frame_set(scene.frame_start)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True)
