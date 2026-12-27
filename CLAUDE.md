# Music Predictioner: rules for anyone (or any AI) changing this repo

- **$0 to run.** GitHub Actions, Releases and public data only. Nothing that needs a card.
- **Legal sources only.** Spotify, YouTube, Shazam, TikTok, Hype Machine, Reddit and the Official Indonesia Chart are links. Never
  scrape them and never put their numbers in a score.
- **No Last.fm.** Its read API needs a paid plan since 1 December 2026, which breaks the $0 rule. If the owner ever gets a key, it stays on
  the phone: no key and no rows in this repo.
- **Apple Music and Shazam charts are links too.** Apple's terms forbid monitoring its services, so its "free" chart feed stays out of
  the score unless its own terms clearly allow this use.
- **Listener numbers never leave `lb_dump.py`.** Save counts only.
- **Count people, not plays.** Fan streaming campaigns fill ListenBrainz's own chart, so never rank by plays.
- **Two underground lanes:** Indonesia and Global. ListenBrainz has few Indonesian listeners, so big pop and dangdut names can look
  tiny there. Never call an artist "underground" from ListenBrainz numbers alone; drop AMI nominees and other known names.
- **"Listeners of Indonesian music" is one day of listening,** never a guess about a person. The group is not saved anywhere.
- **Honest numbers.** Missing is "-", never 0. Under 28 days of history, say "collecting data". Every pick is locked with its date.
  The model's chance is not shown as a percentage until real outcomes confirm it. `simulate.py` results are never quoted as
  real accuracy.
- **Outcomes.** Hit lane: enters the top 50 of our Indonesia chart (7-day) within 28 days. Underground lane: averages at least 1.5x the listeners
  over the next 28 days. Always show precision@10 next to a simple baseline.
- **Covers.** Load 250 px thumbnails from coverartarchive.org only when shown, with a link to the release. Never commit or pack them.
  Artist photos only from Wikimedia Commons, with the photographer and licence. Otherwise draw our own tile.
- **Playback.** Visible official YouTube player, or open in YouTube/Spotify. No downloads, no background audio.
- **App.** Indonesian and English for every string, Galaxy Z Fold8 Wide first, credit "Vibe-coded by Snorbro".
- **Checks.** `python -m pytest -q`. Tests never use the network or the real clock for their results.
