# CW reception reports and the RBN globe

[Italiano](RBN.md) · [README](../README.en.md) · [Updates](UPDATES.md)

V1.2.0 brings [Reverse Beacon Network](https://www.reversebeacon.net/) reports to the web panel and the 10-inch Spotpear touchscreen. Reports arrive over the internet. You can explore them in receive mode without transmitting.

## V1.2.2 · More spots per page

On the web, compact rows adapt to window width. On the 10-inch Spotpear, split view grows from 5 to 7 spots. **Full** grows from 7 to 10, including the globe view. Use the arrows at the bottom to change pages. Swap RBN and the spectrum with **⇄** to read TX and RX in the wider pane.

![Ten simulated reports on V1.2.2](screenshots/rbn-full-122-en.png)

*Example with simulated data. Tap the callsign for details or the highlighted frequency to tune.*

## Find out who heard a station

Set a valid amateur radio callsign to connect to the RBN service.

1. In CW, open **RBN**. On the touchscreen, select **Full** for the expanded view. **X** restores the previous panel layout.
2. The spot list shows the latest report for each callsign in the past 20 minutes. **RX / Countries** counts distinct receivers and identified receiving countries matching the current filters.
3. On the web, choose **Details**. On the touchscreen, tap the callsign. The detailed list includes repeat reports and frequency changes.
4. Filter by band, CW speed, transmitting region, receiving country, minimum SNR, eQSL or Marconi Club. Sort by UTC, frequency, WPM, SNR or receiver count.

**Tuning.** Selecting the frequency of a live spot can tune the VFO. Use the callsign or **Details** to inspect reports while keeping the VFO unchanged. Rotation and zoom affect only the map.

## Who hears me?

Set your station callsign and grid locator. Open RBN with internet access after each controller startup. **Who hears me?** displays up to 2,048 reports of your callsign collected locally in the past 24 hours. Select it again to restore the previous filters.

The Raspberry Pi stores your personal history in `~/.local/state/dye-rbn/mine.json`. The controller reads valid entries after a restart. If the list is empty, check the callsign, RBN connection and filters. Periods when the feed was inactive may leave gaps.

![Touchscreen example showing five receivers and the globe at 4×](screenshots/rbn-touch-4x-en.png)

*Simulated reports on the V1.2.0 Spotpear panel. DEMO and RX1-RX5 are test labels.*

## Read a report

In the example, **RX5** reported DEMO at 09:06 UTC on 7.020 MHz with an SNR of **14 dB**. That is about +2.3 S units above that receiver’s noise floor. The controller divides the SNR by 6 and rounds to one decimal place. At 10 dB it shows +1.7 S. An absolute S-meter reading or a value in dBµV would require the receiver’s noise level and calibration. A dash means SNR was unavailable.

## Explore the globe

Choose **Globe**. The triangle marks the transmitter and dots mark receivers. Orange paths indicate an SNR below 10 dB, blue paths run from 10 to under 20 dB and green paths start at 20 dB. Grey indicates missing SNR.

| Action | Web | 10-inch Spotpear |
| --- | --- | --- |
| Rotate | Drag with the mouse or use the arrows | Drag with a finger or use the arrows |
| Zoom | Scroll over the globe or use **+** and **−** | Tap **+** and **−** |
| Restore the view | **Center** or **Home** with the globe focused | **Center** |

The seven levels are 1×, 1.5×, 2×, 3×, 4×, 6× and 8×. Spot refreshes preserve orientation and zoom. **Center** restores 1×. In a browser you can also focus the globe with Tab and use the arrow keys and **+** and **−** keys.

![Detail of the web globe at 4× with simulated reports](screenshots/rbn-web-4x-en.png)

The globe draws up to 240 distinct paths between available positions. Your station uses the center of your grid square when the locator is valid. Other locations are approximate and based on DXCC entities. Multiple receivers may share one point. Use the list for the full count.
