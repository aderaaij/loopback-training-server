import type { Catalog } from '../i18n'

/**
 * Dutch. English text → Dutch; anything missing shows in English.
 * `npm run i18n` lists what is missing and what is no longer used.
 *
 * Style: "je", never "u". Where Dutch speakers use the English word it stays
 * English and is written the English way: dashboard, admin, admin account,
 * setup, token, server, self-hosted, feedback, online. The phone app's Dutch is
 * the reference for words both share: run, training (a workout), schema (a
 * plan), sessie, coach ("hij"), tussentijden, warming-up, cooling-down, tempo.
 * "De token" (both are accepted; Arden prefers it). A button says what it does in the infinitive ("Annuleren",
 * "Verwijderen"), as the dashboard did from the start ("Inloggen"), where the
 * app follows iOS ("Annuleer"). Names stay as they are: Loopback, Apple
 * Health, Hevy, Claude, ChatGPT.
 *
 * A text that stays English on purpose is still listed, with the English as
 * its translation, so `npm run i18n` does not report it as missing.
 */
export const nl: Catalog = {
  strings: {
    // lib/format.ts
    never: 'nooit',
    now: 'nu',
    '{n}m ago': '{n} min geleden',
    '{n}h ago': '{n} u geleden',
    '{n}d ago': '{n} d geleden',

    // screens/Login.tsx
    'SELF-HOSTED TRAINING': 'SELF-HOSTED TRAINING', // kept in English
    'Invalid username or password': 'Onjuiste gebruikersnaam of onjuist wachtwoord',
    'Too many attempts — wait a minute and try again': 'Te veel pogingen — wacht een minuut en probeer het opnieuw',
    'Pick a username': 'Kies een gebruikersnaam',
    'Password must be at least 8 characters': 'Het wachtwoord moet minstens 8 tekens lang zijn',
    'Passwords do not match': 'De wachtwoorden komen niet overeen',
    'Setup is already complete — sign in instead': 'De setup is al afgerond — je kunt gewoon inloggen',
    'Setup failed — is the server reachable?': 'De setup is mislukt — is de server bereikbaar?',
    'Create your admin account': 'Maak je admin account aan',
    'Fresh install — this account manages members and settings. Athletes, yourself included, get their own account from an invitation link you make afterwards.':
      'Nieuwe installatie — dit account beheert de leden en de instellingen. Sporters, jijzelf ook, krijgen een eigen account via een uitnodigingslink die je daarna maakt.',
    Username: 'Gebruikersnaam',
    'Display name (optional)': 'Weergavenaam (optioneel)',
    Password: 'Wachtwoord',
    'Confirm password': 'Bevestig wachtwoord',
    'Creating account…': 'Account aanmaken…',
    'Create admin account': 'Admin account aanmaken',
    'This screen closes for good once the admin account exists': 'Dit scherm sluit voorgoed zodra het admin account bestaat',
    'Signing in…': 'Inloggen…',
    'Sign in': 'Inloggen',
    'New here? Ask your household admin for an invitation link':
      'Nieuw hier? Vraag de admin van je huishouden om een uitnodigingslink',

    // components/Layout.tsx
    Overview: 'Overzicht',
    Calendar: 'Agenda',
    Workouts: 'Trainingen',
    Plans: "Schema's",
    Notes: 'Notities',
    Health: 'Gezondheid',
    Queue: 'Wachtrij',
    Users: 'Gebruikers',
    System: 'Systeem',
    'checking…': 'controleren…',
    online: 'online',
    unreachable: 'onbereikbaar',
    Settings: 'Instellingen',
    Admin: 'Admin',
    'Read-only': 'Alleen kijken',
    Member: 'Lid',
    'Log out': 'Uitloggen',
    Menu: 'Menu',
    Back: 'Terug',
    'Attention items': 'Wat aandacht vraagt',
    'This account is read-only.': 'Met dit account kun je alleen kijken.',
    'Look round freely: nothing you change here is saved.': 'Kijk gerust rond: niets wat je hier verandert wordt bewaard.',

    // components/ui.tsx
    Conflict: 'Conflict',
    'Something went wrong': 'Er ging iets mis',
    Cancel: 'Annuleren',
    'Working…': 'Bezig…',

    // components/ConnectCards.tsx
    'Connect the iPhone app': 'De iPhone-app verbinden',
    "scan a QR code with the app instead of typing this server's address and your password":
      'scan een QR-code met de app in plaats van het adres van deze server en je wachtwoord te typen',
    'Connect this phone': 'Deze telefoon verbinden',
    'Show QR code': 'QR-code tonen',
    'Connect Claude or another assistant': 'Claude of een andere assistent verbinden',
    'an extension for Claude Desktop, ready-to-paste setup for Claude Code, Cursor and VS Code':
      'een extensie voor Claude Desktop, en een setup om te plakken voor Claude Code, Cursor en VS Code',
    Connect: 'Verbinden',

    // lib/activity.ts (the names of activity types are under TrainingLoadCard)
    Workout: 'Training',
    Unknown: 'Onbekend',
    pending: 'wachtend', // short, for the status pill; the app says "In afwachting"
    fetched: 'opgehaald',
    synced: 'gesynchroniseerd',
    completed: 'voltooid',
    skipped: 'overgeslagen',
    missed: 'gemist',
    planned: 'gepland',
    active: 'actief',
    archived: 'gearchiveerd',

    // screens/Overview.tsx
    'Hey {name}': 'Hoi {name}',
    'Hey there': 'Hoi',
    'no recent data': 'geen recente gegevens',
    today: 'vandaag',
    yesterday: 'gisteren',
    Sleep: 'Slaap',
    'last night': 'afgelopen nacht',
    'Resting HR': 'Rusthartslag',
    HRV: 'HRV',
    Weight: 'Gewicht',
    'Next up': 'Volgende',
    'Calendar →': 'Agenda →',
    'Nothing scheduled in the next 4 weeks — ask your coach to queue a session.':
      'Niets gepland in de komende 4 weken — vraag je coach om een sessie klaar te zetten.',
    'Recent workouts': 'Recente trainingen',
    'All →': 'Alle →',
    'No workouts yet. They arrive from the iPhone app once it is connected.':
      'Nog geen trainingen. Ze komen binnen via de iPhone-app zodra die verbonden is.',
    'Set it up →': 'Instellen →',
    EFFORT: 'INSPANNING',
    'Active plan': 'Actief schema',
    'No active plan. Your LLM coach creates one from a conversation.':
      'Geen actief schema. Je AI-coach maakt er een in een gesprek.',
    'W{week}/{total}': 'W{week}/{total}', // the same in Dutch
    'Current phase ·': 'Huidige fase ·',
    'Ends {date}': 'Eindigt op {date}',
    'Open-ended': 'Zonder einddatum',
    'Waiting for the iPhone to fetch them': 'Wachten tot de iPhone ze ophaalt',
    'Needs attention': 'Vraagt aandacht',
    'What your coach knows': 'Wat je coach weet',
    'Inspect exactly what the LLM sees →': 'Bekijk precies wat de AI ziet →',

    // components/PlanCelebration.tsx
    'Plan complete!': 'Schema voltooid!',
    NOW: 'NU',
    'Sessions done': 'Sessies gedaan',
    Weeks: 'Weken',
    'How was this block?': 'Hoe was dit blok?',
    '{n} of 5': '{n} van 5',
    "What worked, what didn't? Your coach reads this when shaping the next block.":
      'Wat werkte, wat niet? Je coach leest dit bij het maken van het volgende blok.',
    'Not now': 'Niet nu',
    'Wrapping up…': 'Afronden…',
    'Complete plan': 'Schema afronden',
    'Next up: {name}': 'Hierna: {name}',
    'Starts {date} — already on your plans.': "Begint op {date} — staat al bij je schema's.",
    'No {activity} plan lined up yet': 'Er staat nog geen schema voor {activity} klaar',
    'Start a conversation with your coach to shape the next block — your feedback is already saved for them.':
      'Begin een gesprek met je coach om het volgende blok vorm te geven — je feedback ligt al voor hem klaar.',
    'Start a conversation with your coach to shape the next block.':
      'Begin een gesprek met je coach om het volgende blok vorm te geven.',
    Done: 'Klaar',
    '{name} is complete 🎉': '{name} is voltooid 🎉',
    'The plan window has wrapped up.': 'De periode van het schema is voorbij.',
    'Celebrate & wrap up': 'Vieren en afronden',

    // screens/Calendar.tsx
    Completed: 'Voltooid',
    Missed: 'Gemist',
    Skipped: 'Overgeslagen',
    Upcoming: 'Komend',
    'runs from the watch queue · strength from plan schedules':
      "runs uit de wachtrij voor het horloge · kracht uit de schema's",
    'Run and strength session on the same day': 'Run en krachtsessie op dezelfde dag',
    Month: 'Maand',
    Week: 'Week',
    Run: 'Run',
    'Loading schedule…': 'Agenda laden…',
    'Previous month': 'Vorige maand',
    'Next month': 'Volgende maand',
    '+{n} more': '+{n} meer',
    Prev: 'Vorige',
    Next: 'Volgende',
    'This week': 'Deze week',
    Rest: 'Rust',
    'recovery day': 'hersteldag',
    'Hevy routine': 'Hevy-routine',
    strength: 'kracht',
    'watch queue': 'wachtrij voor het horloge',

    // screens/Queue.tsx
    'Too busy': 'Te druk',
    Tired: 'Moe',
    Weather: 'Weer',
    Soreness: 'Spierpijn',
    Motivation: 'Motivatie',
    'Warm-up': 'Warming-up',
    Work: 'Werk',
    Cooldown: 'Cooling-down',
    'Watch queue': 'Wachtrij voor het horloge',
    '{n} feedback': '{n} feedback',
    'Loading queue…': 'Wachtrij laden…',
    'Queue is empty': 'De wachtrij is leeg',
    'Your LLM coach queues structured workouts here; the iOS app syncs them to the Apple Watch. Nothing is waiting right now.':
      'Je AI-coach zet hier trainingen met stappen klaar; de iOS-app zet ze op je Apple Watch. Er staat nu niets klaar.',
    unscheduled: 'zonder datum',
    'Delete queue item': 'Item uit de wachtrij verwijderen',
    'Missed-workout feedback': 'Feedback op gemiste trainingen',
    'No missed workouts': 'Geen gemiste trainingen',
    'When a scheduled session is missed, the iOS app records why — those show up here for review.':
      'Mis je een geplande sessie, dan legt de iOS-app vast waarom — dat zie je hier terug om na te kijken.',
    'Rescheduled → {date}': 'Verplaatst → {date}',
    Rescheduled: 'Verplaatst',
    Adjusted: 'Aangepast',
    Reason: 'Reden',
    Action: 'Actie',
    Acknowledged: 'Gezien',
    'Saving…': 'Opslaan…',
    Acknowledge: 'Markeren als gezien',
    'Delete this queue item?': 'Dit item uit de wachtrij verwijderen?',
    '“{title}” will be removed from the watch queue. The watch will never receive it.':
      '“{title}” wordt uit de wachtrij voor het horloge gehaald. Je horloge krijgt deze training nooit.',
    '“{title}” will be removed from the watch queue.': '“{title}” wordt uit de wachtrij voor het horloge gehaald.',
    Delete: 'Verwijderen',

    // screens/WorkoutDetail.tsx
    'Coach’s analysis': 'Analyse van je coach',
    'Written {date}': 'Geschreven op {date}',
    'Updated {date}': 'Bijgewerkt op {date}',
    Remove: 'Verwijderen',
    'Remove this analysis?': 'Deze analyse verwijderen?',
    'This takes your coach’s analysis off this workout, here and in the phone app. The workout itself stays as it is, and your coach can write a new one.':
      'Hiermee haal je de analyse van je coach van deze training af, hier en in de app op je telefoon. De training zelf blijft zoals hij is, en je coach kan een nieuwe analyse schrijven.',
    'Z1 · Recovery': 'Z1 · Herstel',
    'Z2 · Aerobic': 'Z2 · Aeroob',
    'Z3 · Tempo': 'Z3 · Tempo',
    'Z4 · Threshold': 'Z4 · Drempel',
    'Z5 · Max': 'Z5 · Max',
    'Heart rate': 'Hartslag',
    '{avg} avg · {peak} max': '{avg} gem. · {peak} max',
    '{time} in': 'na {time}',
    Zone: 'Zone',
    'Averaged over ~{n} samples': 'Gemiddelde van ~{n} metingen',
    'Matched the coach’s estimate.': 'Gelijk aan de inschatting van je coach.',
    Effort: 'Inspanning',
    'ACTUAL /10': 'WERKELIJK /10',
    'ESTIMATED /10': 'GESCHAT /10',
    'LLM estimated': 'Geschat door AI',
    Duration: 'Duur',
    'on tgt': 'op doel',
    'Planned session': 'Geplande sessie',
    Planned: 'Gepland',
    Actual: 'Werkelijk',
    Moved: 'Verplaatst',
    'Pain or injury': 'Pijn of blessure',
    'Felt ill': 'Voelde me ziek',
    'Ran out of time': 'Geen tijd meer',
    'Too hard': 'Te zwaar',
    'Felt good': 'Voelde goed',
    'Ran with others': 'Met anderen gelopen',
    'Route was longer': 'Route was langer',
    'Making up for a missed run': 'Een gemiste run ingehaald',
    'Forgot to stop the watch': 'Horloge vergeten te stoppen',
    'Eased off': 'Rustiger aan gedaan',
    'Ran by feel': 'Op gevoel gelopen',
    'Terrain or route': 'Terrein of route',
    'Watch trouble': 'Problemen met het horloge',
    "Did it without the watch's steps": 'Gedaan zonder de stappen op het horloge',
    'Shorter than planned: {actual} of about {planned}': 'Korter dan gepland: {actual} van ongeveer {planned}',
    'Shorter than planned: {actual} of {planned}': 'Korter dan gepland: {actual} van {planned}',
    'Longer than planned: {actual}, planned about {planned}': 'Langer dan gepland: {actual}, gepland ongeveer {planned}',
    'Longer than planned: {actual}, planned {planned}': 'Langer dan gepland: {actual}, gepland {planned}',
    'Most paced steps run slower than their target': 'De meeste stappen met een tempodoel waren langzamer dan hun doel',
    'Run without the planned steps': 'Gelopen zonder de geplande stappen',
    'scheduled {date} · {time}': 'gepland op {date} · {time}',
    'Part of <plan>{name}</plan> ({status})': 'Onderdeel van <plan>{name}</plan> ({status})',
    'No reason given yet': 'Nog geen reden opgegeven',
    '1 km splits': 'Tussentijden per km',
    'avg {pace}': 'gem. {pace}',
    Cadence: 'Cadans',
    '{avg} avg spm': 'gem. {avg} spm',
    'Loading workout…': 'Training laden…',
    'Avg pace': 'Gem. tempo',
    'Avg HR': 'Gem. HS',
    Energy: 'Energie',
    'No heart-rate samples recorded for this session.': 'Voor deze sessie is geen hartslag opgenomen.',
    Route: 'Route',
    'GPS · {n} points · OSM tiles': 'GPS · {n} punten · OSM-kaart',
    'Raw metadata JSON': 'Ruwe metadata (JSON)',
    'Delete workout': 'Training verwijderen',
    'Delete this workout?': 'Deze training verwijderen?',
    'This permanently removes the workout and all its samples from the server. The copy in Apple Health is not affected.':
      'Hiermee verwijder je de training en al haar metingen voorgoed van de server. De kopie in Apple Health blijft staan.',

    // screens/Workouts.tsx
    'Has an analysis from your coach': 'Met een analyse van je coach',
    'This month': 'Deze maand',
    'Run distance': 'Afstand gelopen',
    'Avg run pace': 'Gem. looptempo',
    'all activity types': 'alle soorten activiteit',
    All: 'Alle',
    'Loading workouts…': 'Trainingen laden…',
    'No workouts yet': 'Nog geen trainingen',
    'Workouts arrive automatically once the iOS app is installed and connected — every HealthKit session (Apple Watch, Strava, Hevy, Garmin, Bend) syncs here.':
      'Trainingen komen vanzelf binnen zodra de iOS-app is geïnstalleerd en verbonden — elke sessie uit HealthKit (Apple Watch, Strava, Hevy, Garmin, Bend) komt hier terecht.',
    Activity: 'Activiteit',
    Date: 'Datum',
    Source: 'Bron',
    'Loading…': 'Laden…',
    'Load more': 'Meer laden',

    // screens/Settings.tsx
    Language: 'Taal',
    'Dashboard language': 'Taal van het dashboard',
    'kept in this browser · the phone app follows iOS': 'bewaard in deze browser · de app op je telefoon volgt iOS',
    Automatic: 'Automatisch',
    'Time zone': 'Tijdzone',
    'where you live · decides which day a session or a workout is on':
      'waar je woont · bepaalt op welke dag een sessie of training valt',
    'not set · days are counted in UTC': 'niet ingesteld · dagen worden geteld in UTC',
    'could not be saved · the server may not know this zone':
      'kon niet worden opgeslagen · mogelijk kent de server deze zone niet',
    'Use {zone}': 'Gebruik {zone}',
    'Not set (UTC)': 'Niet ingesteld (UTC)',
    'created {date}': 'aangemaakt op {date}',
    'last used {when}': 'laatst gebruikt {when}',
    'expired {date}': 'verlopen op {date}',
    'expires {date}': 'verloopt op {date}',
    'no expiry': 'verloopt niet',
    'Password changed': 'Wachtwoord gewijzigd',
    'No other sessions existed. This device stays logged in.': 'Er waren geen andere sessies. Dit apparaat blijft ingelogd.',
    'Change password': 'Wachtwoord wijzigen',
    'Changing it signs out every other session; this device stays logged in.':
      'Als je het wijzigt, worden alle andere sessies uitgelogd; dit apparaat blijft ingelogd.',
    'Current password': 'Huidig wachtwoord',
    'New password (min {n} characters)': 'Nieuw wachtwoord (min. {n} tekens)',
    'Confirm new password': 'Bevestig nieuw wachtwoord',
    "Passwords don't match.": 'De wachtwoorden komen niet overeen.',
    Never: 'Nooit',
    '30 days': '30 dagen',
    '90 days': '90 dagen',
    '1 year': '1 jaar',
    'Token created': 'Token gegenereerd',
    "Copy it now — it's shown <b>only this once</b> and can't be retrieved later. Use it as <code>Authorization: Bearer …</code>":
      'Kopieer hem nu — je ziet hem <b>alleen deze ene keer</b> en kunt hem later niet meer opvragen. Gebruik hem als <code>Authorization: Bearer …</code>',
    Copied: 'Gekopieerd',
    'Copy token': 'Token kopiëren',
    'New token': 'Nieuwe token',
    'For a script or integration of your own. It can do everything you can, so for an AI assistant use <b>Connect</b> instead: that token works for the coach only.':
      'Voor een eigen script of koppeling. Hij kan alles wat jij kunt, dus gebruik voor een AI-assistent liever <b>Verbinden</b>: die token werkt alleen voor de coach.',
    Name: 'Naam',
    'My script': 'Mijn script',
    Expires: 'Verloopt',
    'Creating…': 'Genereren…',
    'Create token': 'Genereren', // the dialog's title already says "Nieuwe token"; two words wrap on a phone
    Metric: 'Metrisch',
    Imperial: 'Imperiaal',
    Monday: 'Maandag',
    Sunday: 'Zondag',
    Profile: 'Profiel',
    Units: 'Eenheden',
    'Distance, pace & weight': 'Afstand, tempo en gewicht',
    '{units} · also used by the app and your coach': '{units} · ook voor de app en je coach',
    'miles, min/mi, lb': 'mijlen, min/mi, lb',
    'kilometers, min/km, kg': 'kilometers, min/km, kg',
    'Week starts on': 'Week begint op',
    'first day of the week on the calendar': 'eerste dag van de week in de agenda',
    'Phone app': 'App op je telefoon',
    'AI coach': 'AI-coach',
    'Devices & tokens': 'Apparaten en tokens',
    'Loading tokens…': 'Tokens laden…',
    'Unnamed token': 'Token zonder naam',
    'This device': 'Dit apparaat',
    'Works for the coach only: it cannot manage your account, your tokens or what you share.':
      'Werkt alleen voor de coach: hij kan je account, je tokens en wat je deelt niet beheren.',
    'Coach only': 'Alleen coach',
    Revoke: 'Intrekken',
    'Log out · revoke this session': 'Uitloggen · deze sessie intrekken',
    'Revoke “{name}”?': '“{name}” intrekken?',
    'this token': 'deze token',
    'The device using this token stops authenticating immediately. It can be re-added by logging in again on that device.':
      'Het apparaat met deze token wordt meteen afgemeld. Je voegt het weer toe door op dat apparaat opnieuw in te loggen.',
    'Log out?': 'Uitloggen?',
    "This revokes the web dashboard's token on the server and clears it from this browser.":
      'Hiermee trek je de token van het webdashboard in op de server en wis je hem uit deze browser.',

    // components/BestEfforts.tsx
    'Best efforts': 'Beste prestaties',
    Distance: 'Afstand',
    'All-time': 'Aller tijden',
    'Last {n} days': 'Laatste {n} dagen',
    'New best': 'Nieuw record',
    '1 km': '1 km',
    '5 km': '5 km',
    '10 km': '10 km',
    'Half marathon': 'Halve marathon',
    Marathon: 'Marathon',
    'No best efforts yet. They are read from the kilometre splits of runs recorded with GPS, and the shortest is 1 km.':
      'Nog geen beste prestaties. Ze worden afgelezen uit de tussentijden per km van runs met GPS, en de kortste afstand is 1 km.',
    'The fastest stretch inside a run, on the clock, measured along its kilometre splits.':
      'Het snelste stuk binnen een run, op de klok, gemeten langs de tussentijden per km.',

    // components/TrainingLoadCard.tsx
    // "Belasting" for load, as Dutch trainers say "trainingsbelasting";
    // "training" for a workout, as in the phone app and on the workout's page.
    'Training load · per week': 'Trainingsbelasting · per week',
    'The last 7 days were about {percent}% more load than your usual week.':
      'De laatste 7 dagen gaven ongeveer {percent}% meer belasting dan je gebruikelijke week.',
    'The last 7 days were about {percent}% less load than your usual week.':
      'De laatste 7 dagen gaven ongeveer {percent}% minder belasting dan je gebruikelijke week.',
    'The last 7 days were about the same load as your usual week.':
      'De laatste 7 dagen gaven ongeveer dezelfde belasting als je gebruikelijke week.',
    'The last 7 days cannot be compared with a usual week: no workout in the four weeks before them has an effort score.':
      'De laatste 7 dagen zijn niet te vergelijken met een gebruikelijke week: geen enkele training in de vier weken ervoor heeft een inspanningsscore.',
    '{recent} from {from} to {to} · {usual} in an average week of the {days} days before':
      '{recent} van {from} tot en met {to} · {usual} in een gemiddelde week van de {days} dagen ervoor',
    'Training load per week for the last {weeks} weeks': 'Trainingsbelasting per week over de laatste {weeks} weken',
    'in progress': 'loopt nog',
    'this week': 'deze week',
    Load: 'Belasting',
    Time: 'Tijd',
    'No effort score': 'Geen inspanningsscore',
    'Days without a workout': 'Dagen zonder training',
    'No workouts yet. Once they arrive from the phone, each week’s load shows here.':
      'Nog geen trainingen. Zodra ze vanaf je telefoon binnenkomen, zie je hier de belasting per week.',
    'No workouts in the last {weeks} weeks.': 'Geen trainingen in de laatste {weeks} weken.',
    'None of the workouts in these weeks has an effort score, so there is no load to draw.':
      'Geen van de trainingen in deze weken heeft een inspanningsscore, dus er is geen belasting om te tonen.',
    'Load is a workout’s effort (1 to 10) times its minutes, added up per week. It shows how much you did against what you are used to. It is not a risk score and does not predict injury.':
      'Belasting is de inspanning van een training (1 tot 10) maal het aantal minuten, opgeteld per week. Je ziet hoeveel je deed tegenover wat je gewend bent. Het is geen risicoscore en voorspelt geen blessures.',
    Running: 'Hardlopen',
    Walking: 'Wandelen',
    Cycling: 'Fietsen',
    Strength: 'Kracht',
    Flexibility: 'Mobiliteit',
    'Mixed cardio': 'Gemengde cardio',
    Rowing: 'Roeien',
    Elliptical: 'Crosstrainer',
    Snowboarding: 'Snowboarden',
    Other: 'Overig',
  },
  contexts: {
    // A reason, on the queue's feedback and on a workout's page: "Anders".
    reason: { Other: 'Anders' },
  },
  plurals: {
    // components/PlanCelebration.tsx
    'The {n} session is in the books.': { one: 'De {n} sessie zit erop.', other: 'Alle {n} sessies zitten erop.' },
    // screens/Overview.tsx
    '{n} watch item pending sync': {
      one: '{n} item voor het horloge wacht op synchronisatie',
      other: '{n} items voor het horloge wachten op synchronisatie',
    },
    '{n} missed workout needs review': {
      one: '{n} gemiste training om na te kijken',
      other: '{n} gemiste trainingen om na te kijken',
    },
    '{n} active note': { one: '{n} actieve notitie', other: '{n} actieve notities' },
    // screens/Queue.tsx
    '{n} item': { one: '{n} item', other: '{n} items' },
    '{n} pending': { one: '{n} wachtend', other: '{n} wachtend' },
    // screens/Settings.tsx
    '{n} other session was signed out. This device stays logged in.': {
      one: 'Er is {n} andere sessie uitgelogd. Dit apparaat blijft ingelogd.',
      other: 'Er zijn {n} andere sessies uitgelogd. Dit apparaat blijft ingelogd.',
    },
    '{n} active token': { one: '{n} actieve token', other: '{n} actieve tokens' },
    // screens/WorkoutDetail.tsx
    'Harder than the coach predicted ({n} point) — logged for plan calibration.': {
      one: 'Zwaarder dan je coach voorspelde ({n} punt) — vastgelegd om het schema bij te stellen.',
      other: 'Zwaarder dan je coach voorspelde ({n} punten) — vastgelegd om het schema bij te stellen.',
    },
    'Easier than the coach predicted ({n} point) — logged for plan calibration.': {
      one: 'Lichter dan je coach voorspelde ({n} punt) — vastgelegd om het schema bij te stellen.',
      other: 'Lichter dan je coach voorspelde ({n} punten) — vastgelegd om het schema bij te stellen.',
    },
    // screens/Workouts.tsx
    '{n} workout': { one: '{n} training', other: '{n} trainingen' },
    // components/NutritionCards.tsx (the counted lines only, so far)
    '{total}g total per day on average over {n} logged day · most recent {shown} shown': {
      one: 'gemiddeld {total}g per dag in totaal over {n} gelogde dag · de laatste {shown} getoond',
      other: 'gemiddeld {total}g per dag in totaal over {n} gelogde dagen · de laatste {shown} getoond',
    },
    '{total}g total per day on average · {n} day shown': {
      one: 'gemiddeld {total}g per dag in totaal · {n} dag getoond',
      other: 'gemiddeld {total}g per dag in totaal · {n} dagen getoond',
    },
    'The bars are the most recent {shown} of {n} logged day in this range; the average is over all of them.': {
      one: 'De balken zijn de laatste {shown} van {n} gelogde dag in deze periode; het gemiddelde is berekend over alle dagen.',
      other:
        'De balken zijn de laatste {shown} van {n} gelogde dagen in deze periode; het gemiddelde is berekend over alle dagen.',
    },
    // components/BestEfforts.tsx
    '{n} run without GPS splits is not counted.': {
      one: '{n} run zonder tussentijden telt niet mee.',
      other: '{n} runs zonder tussentijden tellen niet mee.',
    },
    // components/TrainingLoadCard.tsx
    'Not enough history yet to compare the last 7 days with a usual week: that takes four weeks, and there is {n} day so far.':
      {
        one: 'Nog te weinig geschiedenis om de laatste 7 dagen met een gebruikelijke week te vergelijken: daar zijn vier weken voor nodig, en er is nu {n} dag.',
        other:
          'Nog te weinig geschiedenis om de laatste 7 dagen met een gebruikelijke week te vergelijken: daar zijn vier weken voor nodig, en er zijn nu {n} dagen.',
      },
    '{n} workout in these weeks has no effort score and is not in the load ({time}).': {
      one: '{n} training in deze weken heeft geen inspanningsscore en telt niet mee in de belasting ({time}).',
      other: '{n} trainingen in deze weken hebben geen inspanningsscore en tellen niet mee in de belasting ({time}).',
    },
  },
}
