# PS5 Data Transfer: behaviour and known cases

**English** · [Español](TRANSFER.es.md)

How Savesmith behaves when it talks to the PS5. The cases come from Save Garage's public documentation (its README,
`docs/transfer-network.md` and the notes of its copy of GarlicTransfer), which found them with many users. The
behaviour is reimplemented with our own code on top of GarlicTransfer: there is no Save Garage code in Savesmith.

## Download (`flows.Flows.start_download`)

One task and one Data Transfer session:

1. Checks there are about 2 GB free (`no_space`).
2. Connects (`connecting`) and waits for the power button (`power`). The console's button has to be pressed for one
   second and let go: it beeps when let go, and if it is held, the PS5 turns off.
3. Reads the list (`reading_list`). If only one PS5 user has saves of the game, it downloads them without asking. If
   there are several, it asks (`choose`) while the PS5 waits in Data Transfer.
4. Downloads (`downloading`), ends the session (the PS5 restarts) and keeps the originals in `original/` atomically:
   first into `original.part` with their hashes, then a rename.
5. Decrypts with GarlicSaves.

Automatic retry: only one, before the power button prompt and with nothing downloaded.
- If GarlicSaves was slow with the keys (`key_timeout`), after 5 s.
- If it rate-limited them (`key_rate_limited`), once its Retry-After has passed (60 s if it gives none; if it asks for
  more than 75 s, no retry).

In every other case the task ends with a code, and the page explains what happened and the steps:

| Code | What happened |
|---|---|
| `power_closed` | The PS5 closed the connection at the power step (`EOFError ... 0/24 bytes`): it went into rest mode or turned off. It needs a full restart; retrying doesn't help. |
| `power_timeout` | Nobody pressed the button in time (the PS5's result 0x12 too). The pairing is kept. |
| `console_rejected` | The PS5 turned the request down. |
| `pairing_rejected` | The PS5 no longer takes the saved pairing; Savesmith sets it aside and you pair again. |
| `console_timeout` | The PS5 didn't answer. Another tool (GarlicTransfer, Save Garage) may be using Data Transfer. |
| `key_timeout`, `key_rate_limited`, `key_refused` | GarlicSaves was slow, rate-limited or refused the sign-in. The record of key requests decides (`keyrelay.Derivation`). |
| `garlic_down` | Sending: the GarlicSaves API doesn't answer. Checked before asking to delete the save. |
| `no_save`, `cancelled`, `download_failed` | No saves of the game, cancelled by the user, or any other failure. |

After 90 s at the power step, the page explains what to check.

## Send-back: what it does and what is pending

It already:
- Encrypts before asking anything of the PS5.
- Keeps the originals.
- Starts `dt_source` with the expected host, the automatic power button, ports 1004/1005/1006, exit on closed stdin
  and the user record (key 0x8c0).

Tested on 21 Dec 2026 with a "hardware 3" PS5 on firmware 14.42 (14420001). The send-back works in two sessions:
1. The PS5 searches (`SRCH`, `LAUNCH4`), opens control over IPv4 and data over **IPv6 link-local**.
2. It reads the catalogue (`0xb2`), asks for a 4 MB Echo `0x92` and restarts (`0xa1`, `0xb0`).
3. It connects again (`0x93`), downloads the 4 files (`GFP5 file complete`, final header) and confirms with `0xb3` and
   `0x94`.

After that confirmation no `[cmd] session ended` comes, so the send-back counts as done on `0xb3` and then `0x94`.
The 4 MB Echo, which blocked on 14.40 (Save Garage issue #126), doesn't stop the send-back on 14.42.
`dt_source` needs standard input open: with `DT_EXIT_ON_EOF=1` and `DEVNULL` it exits as it starts.

Pending, in the light of the first real send-back:
- **IPv6.** "Hardware 3" PS5s (like the test one, firmware 14.42) ask for the data over IPv6. The PC's adapter needs
  IPv6. If the PS5 doesn't open the data connection over IPv6 within about 20 s, Save Garage switches to IPv4 and
  remembers it for that console. With NW-102265-6 the PS5 only takes global IPv6.
- **Firmware 14.40.** The send-back on 14.40 hung at the 4 MB "Echo" `0x92` (Save Garage issue #126); worth watching.
- **CE-120064-3** ("nothing to transfer"): the save is still on the PS5. It has to be deleted before sending.
- **Don't press the PS5's button during the send-back:** Savesmith does it (`DT_AUTO_POWER`). Pressing it puts it into rest
  mode.
- **Watchdog:** if the PS5 stops sending data, warn instead of waiting forever.
- **Windows firewall check**, read-only: TCP 1004-1005 and UDP 1006 on the Private profile, and Network Discovery on.

## Pairing

- Click Pair first and open Data Transfer on the PS5 within 5 minutes.
- CE-112025-1 is usually the firewall, a guest network with client isolation, or a VPN.
- The Windows network should be on the Private profile.
