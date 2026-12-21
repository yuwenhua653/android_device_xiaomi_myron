#  Device Tree for Redmi K90 Pro Max / Poco F8 Ultra (myron)

## Stock input for this branch

Use the China full OTA for Redmi K90 Pro Max, `OS4.0.6.0.XPMCNXM` (Android 17).
Both lists use the same Myron dump for device and platform files.

Use `lineage-24.0` for the device, device common, vendor, vendor common
and all three kernel repositories. Keep the OS4 profiles together. Enable
Git LFS before syncing vendor sources. Apply the [platform patches](patches/README.md)
before building to include the Myron lock-screen charging indication and
camera thermal hints.

Run `./extract-files.py /absolute/path/to/dump` from this device directory
in an Android source checkout. The dump must include `odm`, `vendor`,
`system`, `system_ext` and `product`. The common extractor updates
only `vendor/xiaomi/sm8850-common/profiles/myron`. Keep the common root
build files and the Nezha profile in place. As in the reference tree, the
firmware list is separate and the product does not add the 43 A/B firmware
images to incremental or full OTA updates through this extractor.

Based on [K90PM-Development Myron](https://github.com/K90PM-Development/android_device_xiaomi_myron/tree/71c4d56f901c71681e26d2609ef9550f4fda4bf1)
and [SM8850 common](https://github.com/K90PM-Development/android_device_xiaomi_sm8850-common/tree/63107bcaef5209934ad173063a8336d3c32a7d3a).

## Spec Sheet

| Feature                 | Specification                                                              |
| :---------------------- | :--------------------------------                                          |
| CPU                     | 2x4.6 GHz Oryon V3 Phoenix L + 6x3.62 GHz Oryon V3 Phoenix M|
| Chipset                 | Qualcomm SM8850-AC Snapdragon 8 Elite Gen 5 (3 nm)                                      |
| GPU                     | Adreno 840                                                                 |
| Memory                  | 12 GB / 16 GB                                                                |
| Shipped Software        | Android 16, HyperOS 3                                                        |
| Storage                 | 256 GB / 512 GB / 1 TB                                                           |
| Battery                 | Si/C Li-Ion 7560 mAh (china) / 5,300 mAh (global)                                                                   |
| Dimensions              | 163.3 x 77.8 x 7.9 mm                               |
| Display                 | 6.9 inches, 116.6 cm2 (~91.8% screen-to-body ratio)                       |
| Rear Camera             | 50 MP, f/1.7, 23mm (wide), 1/1.31", 1.2µm, dual pixel PDAF, OIS                            |
|                         | 50 MP, f/3.0, 115mm (periscope telephoto), 1/2.76", 0.64µm, PDAF (30cm - ∞), OIS, 5x optical zoom                                     |
|                         | 50 MP, f/2.4, 18mm, 102˚ (ultrawide), 1/2.88", 0.61µm                                                   |
| Front Camera            | 32 MP, f/2.2, 21mm (wide), 1/3.44", 0.64µm                                            |
| Release Date            | October 2025                                                               |

## Device Picture

![Redmi K90 Pro Max](https://cdn.beebom.com/mobile/redmi-k90-pro-max-front-back-1.png)
![Redmi K90 Pro Max](https://cdn.beebom.com/mobile/redmi-k90-pro-max-front-back-2.png)
![Redmi K90 Pro Max](https://cdn.beebom.com/mobile/redmi-k90-pro-max-front-back.png)
