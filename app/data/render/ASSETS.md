# Render-only assets

These CC0 assets from [Poly Haven](https://polyhaven.com/license) are not evidence of the installed products, the species on the lot, or the view at this address. They only replace generic preview materials/trees in the snapshot sent to the renderer. The browser's editable scene still uses its original assets.

- `tree-leafy.glb` and `tree-bare.glb`: [Island Tree 02](https://polyhaven.com/a/island_tree_02), 1K glTF converted with `unreal/remote/prepare_tree.py`. The bare variant keeps bark and branches only. Both use the existing site's trunk anchor and modeled height.
- `white_oak_veneer_*`: [White Oak Veneer](https://polyhaven.com/a/white_oak_veneer), 1K diffuse, GL normal and roughness maps.
- `marble_01_*`: [Marble 01](https://polyhaven.com/a/marble_01), 1K diffuse, GL normal and roughness maps.
- `day-sky.jpg`: [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky), tone-mapped panorama resized to 2048×1024. Sky only; not an Austin skyline.

- `white_plaster_02_*`: [White Plaster 02](https://polyhaven.com/a/white_plaster_02); diffuse normalized to the scene’s pale painted finish, normal/roughness from the original 1K maps.
- `concrete_floor_02_*` and `asphalt_track_*`: [Concrete Floor 02](https://polyhaven.com/a/concrete_floor_02) and [Asphalt Track](https://polyhaven.com/a/asphalt_track), 1K maps used as visual substitutes, not product identifications.
- `prepare_bare_tree.py` removes foliage before simplifying bark and branches; this preserves more twig detail than reusing the leaf-heavy simplification.
- `grass_medium_01_*`: [Grass Medium 01](https://polyhaven.com/a/grass_medium_01), 1K diffuse, GL normal and roughness for context turf; does not replace the mapped gravel lot.
