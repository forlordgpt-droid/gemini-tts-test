# Storytelling Studio 0.1.2
Native offline Android recording prototype. Android 8+. No network permission or external service. Import UTF-8 TXT/Markdown or paste text, record passages, review/retake, accept, resume and export a WAV or ZIP with script, passage timestamps and raw recordings. Target pace is an estimate, not speech recognition. Voice-following, word-level subtitles, AI coaching, true noise suppression and automatic recognition of retakes are not implemented. Debug APK for personal device testing; future builds may use different signing keys. Save production packs before uninstalling. Local audio is stored in private app storage; deleting the app deletes its local projects.

Version 0.1.1: fixed recording controls below independently scrolling script text; compact monitoring and a More menu for settings, export and exit.

Version 0.1.2: More > Listen / export ready passages. Lists contiguous runs of accepted recordings, plays combined clean audio with seek/pause/replay, and exports a single clean or natural WAV per run without requiring story completion. Missing passages are never silently skipped. Uses buffered audio reading for faster assembly.
