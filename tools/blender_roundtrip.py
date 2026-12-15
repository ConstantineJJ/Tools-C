"""Matched material previews for disposable GLB probes. No automatic visual pass."""
from pathlib import Path


def preview(folder, names, frame, before=None):
    from blender_capture import capture_viewport
    return capture_viewport(folder, view='three_quarter', mode='material_preview',
                            target='asset', transparent=True, object_names=names, frame=frame, resolution=256,
                            framing=before['framing'] if before else None)


def pixels(path):
    import bpy
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        return image.pixels[:]
    finally:
        bpy.data.images.remove(image)


def compare_previews(before, after):
    import hashlib
    for key in ('view', 'mode', 'frame', 'resolution', 'framing', 'camera_matrix', 'projection',
                'ortho_scale', 'lighting', 'channel', 'blender_version', 'pixel_aspect'):
        if before[key] != after[key]:
            raise ValueError('Incomparable renders: ' + key)
    frames = []
    for item in (before, after):
        path = Path(item['path'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('Capture hash mismatch')
        frame = pixels(path)
        if len(frame) != 4 * item['resolution'][0] * item['resolution'][1] or not any(frame[3::4]):
            raise ValueError('Invalid or empty evidence')
        frames.append(frame)
    a, b = frames
    # Ignore fully transparent background so small assets do not dilute the metric.
    deltas = [max(abs(a[i+j] - b[i+j]) for j in range(4))
              for i in range(0, len(a), 4) if a[i+3] or b[i+3]]
    return dict(status='VISUAL REVIEW REQUIRED', before=before['path'], after=after['path'],
                metric='max absolute linear RGBA channel delta per foreground pixel',
                pixels=len(deltas), mean=sum(deltas)/len(deltas), peak=max(deltas),
                fraction_above_002=sum(d > .02 for d in deltas)/len(deltas))
