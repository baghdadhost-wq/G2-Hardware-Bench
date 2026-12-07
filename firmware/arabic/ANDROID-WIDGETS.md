# Android text through the stock notification widgets

The stock parser completed for two synthetic Android JSON messages containing a title and message. Selecting Unicorn's Cortex-M instruction mode resolves the earlier IPSR error. The input exercises the parser directly. It does not establish a Bluetooth connection or exercise notification delivery.

The test then followed the list view's actual argument loads and setter call using the existing notification title and detail widgets in a stock24 dashboard snapshot. The stock setter allocated SRAM and copied each UTF-8 field. Clearing the caller's string left the widget copy intact in all six trials. The title and body trials are isolated from one another so a failed layout cannot contaminate the following trial.

Both ASCII controls returned from the setter. All four Arabic trials reached font lookup during refresh and stopped. The fallback font object at 0x20005b54 had a zero font descriptor in this snapshot. The last lookup entry records the Unicode character, font object and descriptor. This result describes the captured emulator state. It does not establish how a paired or provisioned physical device behaves.

## Repeat the experiment

Run the pinned stock24 dashboard scenario described in the project. At the final paused checkpoint that writes main-state-sram.bin, capture the board's ITCM alongside SRAM using the Renode monitor Python statement below. Use the same run for both files.

```python
File.WriteAllBytes('/tmp/itcm-snapshot.bin', bus.ReadBytes(0, 0x40000, True))
```

With Unicorn 2.1.4, run the command below from the repository root.

```sh
python firmware/arabic/android_widget_probe.py stock-main.bin main-state-sram.bin /tmp/itcm-snapshot.bin
```

The authenticated asset provisioning or supported initialization path, if any, for the fallback font has not been established. The fixed board's ATT scenarios cover MTU and time exchanges. A normal phone notification transport and the active notification view still need to be exercised on the running board. The standalone Arabic renderer has not been installed as the font provider for this view. No Arabic notification panel capture, real latency, physical boot, or recovery result was obtained.

## Font integration trial

Repeat the command with `--atlas /path/to/atlas.h --library /path/to/text.so` using the outputs built as described in RUNTIME.md. The fixture converts the project's Noto atlas into LVGL character maps and glyph records. In the isolated replay it supplies this resource to the otherwise uninitialized fallback font and calls the project's host-built shaping function on the parsed strings. All four Arabic setter calls now return, retain their own text and look up presentation forms using the fixture descriptor. The ASCII control passes in both configurations.

The paired results are in evidence/android-widgets.json and evidence/android-widgets-font.json. Each widget update starts from the parsed message state. The test does not boot a modified image. The font data and shaping step are supplied by the test harness. Finishing the firmware integration requires the view itself to select the Arabic font and call shaping with a separately sized output buffer, a supported resource lifetime and a redraw on the real guest display. Font metric lookup alone does not verify bitmap decode or the final pixels.
