# Musicallibration: rules for anyone (or any AI) changing this repo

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
  tiny there. Never call an artist "underground" from ListenBrainz numbers alone; drop AMI nominees and other known names
  (`KNOWN` in `clean.py`). That list is for the underground lanes only: a big name in the top 50 or the hit lane has earned its place.
- **"Listeners of Indonesian music" is one day of listening,** never a guess about a person. The group is not saved anywhere.
- **Match by name only when the name is unique in MusicBrainz worldwide.** Otherwise Korea's SEVENTEEN counts for Indonesia's Seventeen.
- **One download connection to MetaBrainz, never more.** Their server sends about 0.9 MB/s. Resume and save as you go instead.
- **Honest numbers.** Missing is "-", never 0. Under 28 days of history, say "collecting data". Every pick is locked with its date.
  The model's chance is not shown as a percentage until real outcomes confirm it. `simulate.py` results are never quoted as
  real accuracy.
- **Hit lane = chance of entering the top 50,** not fastest growth. On our first 13 real days, pure growth found 0 or 1 of 10 entrants and "closest
  below the top 50" found 2 to 4. That simple rule is the baseline; keep it as strong as possible.
- **Clean before ranking** (`clean.py`): one row per song, no Christmas songs, no nameless artists, no falling or old songs in the hit lane. A song's
  id in `same_song.json` never changes, or locked picks could not be judged.
- **When the counting changes, raise `RULES` in `lb_dump.py`,** so days that are still online are counted again.
- **Outcomes.** Hit lane: enters the top 50 of our Indonesia chart (7-day) within 28 days. Underground lane: averages at least 1.5x the listeners
  over the next 28 days. Always show precision@10 next to a simple baseline.
- **Covers.** Load 250 px thumbnails from coverartarchive.org only when shown, with a link to the release. Never commit or pack them.
  Artist photos only from Wikimedia Commons, with the photographer and licence. Otherwise draw our own tile.
- **Playback.** Visible official YouTube player, or open in YouTube/Spotify. No downloads, no background audio.
- **Daily at 09:00 WIB.** GitHub starts scheduled runs hours late or skips them (since late November 2026), so one is asked for every hour. `when.py`
  lets only one between 06:20 and 09:00 WIB, or a late one, do the work. `visible_from` makes the app reveal the list on time. A locked day never changes.
- **Lane D is the owner's own finds** (`finds.py`), typed in a private Google Sheet and sent by `scheduler/Code.gs`. They never influence A, B or C.
  A find is dated by the first run that saw it, and a deleted miss still counts. Never send or publish the private note column.
- **The name is Musicallibration.** The package `net.pujakarya.musicpredictioner`, the address `musicpredictioner-login://callback` and the signing key
  keep the old name, or installed copies could not be updated.
- **Look: jukebox.** Picks are title strips with codes: A1 to A10 hits, B1 to B10 underground Indonesia, C1 to C10 underground global, D1 and up own finds. Walnut,
  cherry red, amber glow, cream paper. Small text by default with a text-size slider. Original artwork only, no real jukebox model.
- **Links.** Spotify first, YouTube Music second, on every strip. Exact link when MusicBrainz has one, otherwise a search link.
- **App.** Indonesian and English for every string, Galaxy Z Fold8 Wide first, credit "Vibe-coded by Snorbro".
- **Checks.** `python -m pytest -q` and `node scheduler/test.js`. Tests never use the network or the real clock for their results.
