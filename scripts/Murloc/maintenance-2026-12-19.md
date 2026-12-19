# Murloc maintenance — 2026-12-19

## Administrator access and lid
- MurlocWindows runs at interactive logon with Highest privileges on this PC. UAC remains enabled. Fresh installations remain Limited by default; elevation is an explicit opt-in.
- On AC, lid closure does not suspend Windows and idle sleep is disabled. On battery, lid closure hibernates; existing battery idle timeout is unchanged.
- MurlocLidLock is a separate limited interactive logon task. lid-lock.ps1 subscribes to the Windows lid power notification and calls LockWorkStation on closure. Its local log records registration and lock results.
- Verified remotely after closing the lid on AC: LockWorkStation=True, Murloc task Running/Highest and administrator token True. GUI automation may not work on a locked desktop; battery hibernation was not physically tested.
- To reproduce on an existing installation, copy lid-lock.ps1 and configure-admin-lid.ps1 to the private Murloc installation directory and run configure-admin-lid.ps1 from an elevated Windows PowerShell. It creates the lid task, checks registration, applies power settings and elevates the existing MCP task. Restart MurlocWindows from an elevated shell after finishing active jobs. The connection will briefly drop.
- To revert, use an elevated shell to stop/unregister MurlocLidLock and set MurlocWindows principal RunLevel to Limited, then restart it. Restore the desired power settings separately.
- The remote connector URL is a bearer secret; with elevation it grants administrator command execution. Never commit connector.txt, tokens, private URLs or logs. Stop Funnel and rotate the secret if exposed. Prefer limited access on other machines.

## Docker WSL disk
- Both docker and kali-linux were initially stopped. Docker reported no images, containers or build cache; one inactive local volume (194.7 MB). Linux root filesystem used about 1.3 GiB.
- Docker VHDX logical length: 58.501 GiB. NTFS sparse allocated ranges total: 19.565 GiB. C: free: 60.19 GiB. Logical length is not physical consumption.
- Ran fstrim on Docker root and terminated only the docker distro. No Docker data deleted.
- DiskPart compact failed first due to malformed select syntax, then because the VHDX is sparse. No successful compaction or measured free-space gain. Do not clear the sparse flag blindly or unregister the distro. Kali was not modified.
- For future diagnostics use fsutil sparse queryflag and fsutil file queryallocranges on the stopped VHDX; sum allocated lengths instead of using file length. Consider a separately planned and verified backup/export/import only if further reclamation is needed.
