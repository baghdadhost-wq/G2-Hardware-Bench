# Notification ingress on stock 2.4.0.24

The test ran on stock main with SHA-256 df8cfddf3bd29a8351129a8364a8e0dafb347ffc7bfcbca5b52fdd973a7cce4a. The Blackwall stock24 dashboard scenario produced a 576 × 288 screen capture and a final 3.5 MiB SRAM snapshot. That screen capture belongs to the dashboard.

## iOS callback and view

Unicorn 2.1.4 executed the original callback at 0x4e5788, including its bounded copy and terminating zero. The test supplied already-assembled, synthetic attribute descriptors for two consecutive messages. Attribute 1 writes a 64-byte title field starting at 0x2006ef6c. Attribute 3 writes a 512-byte message field starting at 0x2006efec. The lengths are byte capacities including the terminator. The second message uses shorter strings to exercise replacement on the same CPU and record.

The list view prepares the title and body arguments at 0x593d7e and 0x593dca and calls lv_label_set_text at 0x593d84 and 0x593dd0. The test separately executes those argument loads using the callback record as the view input. It reads the exact UTF-8 bytes at the call sites and passes them to the host build of arabic_paragraph. Each of the four resulting buffers contained ink and had a different digest. See evidence/notification-attributes.json for the input and output pairs.

## Android inspection

The Android JSON parser at 0x4a3e62 reads android_notification and populates title, subtitle and message at record offsets 0x68, 0xa8 and 0xe8. Those offsets match the notification list view. A separate attempt to execute the whole JSON parser with the SRAM snapshot stopped at 0x4426a2 (Unicorn invalid instruction) before a title was copied. Android end-to-end reception remains open.

## Reproduction

Build text.so as described in RUNTIME.md. From the repository root run:

```sh
python firmware/arabic/notification_probe.py stock-main.bin /path/to/text.so --sram /path/to/main-state-sram.bin
```

Omit --sram for an isolated run on zero-initialized RAM. Both runs produced the same four raster digests. The harness supplies the record pointer and widget table and stops before the setter. It does not exercise the BLE transport, event queue, allocator, widget refresh or display. The callback records have fixed capacity and can be reused by subsequent notifications. A production integration still needs an owned render surface per displayed label, confirmation of its lifetime through redraw and teardown, and an observed path from a queued notification to the actual panel. Test consecutive notifications through that path and capture each panel frame before claiming retail integration or measuring notification latency.
