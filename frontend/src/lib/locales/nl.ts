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
    'The server is busy — wait a moment and try again':
      'De server heeft het druk — wacht even en probeer het opnieuw',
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

    // screens/Plans.tsx
    Current: 'Huidig',
    Archived: 'Gearchiveerd',
    'Loading plans…': "Schema's laden…",
    'No plans yet': "Nog geen schema's",
    'Training plans are created by your LLM coach in conversation — goals, guardrails, phases, and a weekly schedule all land here.':
      "Trainingsschema's maakt je AI-coach in een gesprek — doelen, grenzen, fases en een weekindeling komen allemaal hier terecht.",
    open: 'open', // the same in Dutch

    // screens/PlanDetail.tsx
    'by week {week}': 'uiterlijk in week {week}',
    'W{week}': 'W{week}', // the same in Dutch
    Plan: 'Schema',
    'Loading plan…': 'Schema laden…',
    Phases: 'Fases',
    'Phase {n}': 'Fase {n}',
    CURRENT: 'NU',
    Goals: 'Doelen',
    Race: 'Wedstrijd',
    'A race': 'A-wedstrijd',
    'B race': 'B-wedstrijd',
    Guardrails: 'Grenzen',
    'Schedule check': 'Schemacontrole',
    sound: 'in orde',
    'pace-estimated': 'geschat via tempo',
    'Upcoming weeks': 'Komende weken',
    'wk {date}': 'wk {date}', // the same in Dutch
    '<b>{distance}</b> planned (+{done} done)': '<b>{distance}</b> gepland (+{done} gedaan)',
    '<b>{distance}</b> planned': '<b>{distance}</b> gepland',
    'long {distance}': 'langste {distance}',
    '{ratio}× base': '{ratio}× basis',
    'no baseline': 'geen basis',
    'Deterministic checks vs your last 4 weeks of training · ≈ volumes rest on a pace estimate':
      'Controles met vaste regels, vergeleken met je laatste 4 weken training · volumes met ≈ zijn geschat op basis van tempo',
    'Weekly schedule': 'Weekindeling',
    Sessions: 'Sessies',
    '{weeks} wk from {date}': '{weeks} wk vanaf {date}',
    'Next sessions': 'Volgende sessies',
    'Athlete context': 'Context van de sporter',
    Background: 'Achtergrond',
    'unrecognised key': 'onbekende sleutel',
    'Queued sessions from this plan': 'Sessies uit dit schema in de wachtrij',

    // lib/activity.ts: note kinds
    Decision: 'Besluit',
    Preference: 'Voorkeur',
    Constraint: 'Beperking',
    Context: 'Context', // the same in Dutch
    Observation: 'Observatie',
    Blocker: 'Blokkade',
    Feedback: 'Feedback', // kept in English
    Decisions: 'Besluiten',
    Preferences: 'Voorkeuren',
    Constraints: 'Beperkingen',
    Contexts: 'Context',
    Observations: 'Observaties',
    Blockers: 'Blokkades',
    Feedbacks: 'Feedback', // kept in English

    // screens/Notes.tsx
    'Edit note': 'Notitie bewerken',
    'Correcting the coach’s memory is a first-class action — the LLM reads this back.':
      'Het geheugen van je coach corrigeren hoort er gewoon bij — de AI leest dit terug.',
    Kind: 'Soort',
    'Body (optional)': 'Tekst (optioneel)',
    Importance: 'Belang',
    'Expires (optional)': 'Verloopt (optioneel)',
    Save: 'Opslaan',
    'Loading context…': 'Context laden…',
    'What your coach sees': 'Wat je coach ziet',
    'Resolved active plan': 'Gevonden actief schema',
    'No active plan resolved.': 'Geen actief schema gevonden.',
    'Ranked notes fed to LLM': 'Notities voor de AI, op volgorde',
    'No notes in the context window.': 'Geen notities in het contextvenster.',
    'Expired & low-importance notes are omitted. Edit or delete any note to correct what the coach remembers.':
      'Verlopen notities en notities van weinig belang worden weggelaten. Bewerk of verwijder een notitie om te corrigeren wat je coach onthoudt.',
    'Coach notes': 'Coachnotities',
    'Loading notes…': 'Notities laden…',
    'No notes yet': 'Nog geen notities',
    'As you talk to your LLM coach it distils decisions, preferences, constraints and observations into notes here — its memory between conversations.':
      'Terwijl je met je AI-coach praat, vat hij besluiten, voorkeuren, beperkingen en observaties hier samen in notities — zijn geheugen tussen gesprekken door.',
    'life context': 'persoonlijke context',
    Expired: 'Verlopen',
    Edit: 'Bewerken',
    'Delete this note?': 'Deze notitie verwijderen?',
    'The coach will no longer see it in any future conversation.':
      'Je coach ziet deze notitie in geen enkel volgend gesprek meer.',

    // screens/Health.tsx
    '{n}d': '{n} d',
    '30d': '30 d',
    '90d': '90 d',
    '1y': '1 jr',
    'Recovery · resting HR + HRV': 'Herstel · rusthartslag + HRV',
    'RHR {n} bpm': 'Rust {n} bpm',
    'HRV {n} ms': 'HRV {n} ms', // the same in Dutch
    'Sleep · weekly': 'Slaap · per week',
    '{value} avg': 'gem. {value}',
    'Asleep · avg': 'Geslapen · gem.',
    Asleep: 'Geslapen',
    Deep: 'Diep',
    Core: 'Kern',
    REM: 'REM', // the same in Dutch
    'No stage breakdown recorded.': 'Geen slaapfases vastgelegd.',
    'Stage unknown': 'Fase onbekend',
    'Nothing recorded.': 'Niets vastgelegd.',
    'Body fat': 'Vetpercentage',
    'Lean mass': 'Vetvrije massa',
    'VO2 max': 'VO2 max', // the same in Dutch, as in the app
    'Steps · weekly average': 'Stappen · weekgemiddelde',
    'Daily steps': 'Stappen per dag',
    'Steps · avg/day': 'Stappen · gem./dag',
    Steps: 'Stappen',
    'Active · avg/day': 'Actief · gem./dag',
    'Active energy': 'Actieve energie',
    'Health trends': 'Gezondheidstrends',
    'Loading metrics…': 'Metingen laden…',
    'No health data in this range': 'Geen gezondheidsgegevens in deze periode',
    'Daily metrics (sleep, resting HR, HRV, weight, steps) come from the iOS app, or from Garmin Connect if you switched that on in Settings. Widen the range, or check that the app is logged in.':
      'Dagelijkse metingen (slaap, rusthartslag, HRV, gewicht, stappen) komen uit de iOS-app, of uit Garmin Connect als je dat bij Instellingen hebt aangezet. Kies een langere periode of controleer of de app is ingelogd.',
    'week of {date}': 'week van {date}',

    // components/SleepTimesChart.tsx
    'Sleep times': 'Slaaptijden',
    'Sleep times · weekly average': 'Slaaptijden · weekgemiddelde',
    'Fell asleep': 'In slaap gevallen',
    'Woke up': 'Wakker geworden',
    'Awake': 'Wakker',
    'Awakenings': 'Keren wakker',
    'Not enough nights yet for your usual times.': 'Nog te weinig nachten voor je gebruikelijke tijden.',
    'Each night is in the time of where you slept, or of your home time zone ({zone}) when that is not known.':
      'Elke nacht staat in de tijd van waar je sliep, of in je eigen tijdzone ({zone}) als dat niet bekend is.',
    'Each night is in the time of where you slept, or of this browser’s time zone ({zone}) when that is not known. Set your own in Settings, under Calendar.':
      'Elke nacht staat in de tijd van waar je sliep, of in de tijdzone van deze browser ({zone}) als dat niet bekend is. Stel je eigen tijdzone in bij Instellingen, onder Agenda.',

    // components/UsualCharts.tsx and lib/usualRange.ts
    'Not enough readings yet for your usual range': 'Nog te weinig metingen voor je gebruikelijke bereik',
    'Usual {low}–{high} {unit}': 'Gebruikelijk {low}–{high} {unit}',
    'Last 7 days {recent} · usual {low}–{high} {unit}': 'Laatste 7 dagen {recent} · gebruikelijk {low}–{high} {unit}',
    'The shaded band is your own usual range: where most of your days lay in the four weeks before the last seven days. Ordinary days fall outside it too. It is a description, not a health check.':
      'De gekleurde band is je eigen gebruikelijke bereik: waar de meeste dagen lagen in de vier weken vóór de laatste zeven dagen. Ook gewone dagen vallen er weleens buiten. Het is een beschrijving, geen gezondheidscheck.',
    'Breathing rate': 'Ademhaling',
    'breaths/min': 'ademh./min',

    // components/NutritionCards.tsx
    Carbs: 'Koolh.',
    Protein: 'Eiwit',
    Fat: 'Vet',
    'Macros · grams per day': "Macro's · gram per dag",
    partial: 'gedeeltelijk',
    Total: 'Totaal',
    'Energy in vs out · kcal per day': 'Energie in vs. uit · kcal per dag',
    'Food logged': 'Gelogd eten',
    'Burned · active + resting': 'Verbruikt · actief + in rust',
    'Daily energy intake compared with energy burned, in kilocalories':
      'Energie-inname per dag vergeleken met verbruikte energie, in kilocalorieën',
    'still logging': 'wordt nog gelogd',
    Burned: 'Verbruikt',
    '· active': '· actief',
    '· resting': '· in rust',
    Balance: 'Balans',
    "Today's burn is only the hours elapsed so far, so it isn't paired.":
      'Het verbruik van vandaag telt alleen de uren tot nu toe, dus het wordt niet vergeleken.',
    'Resting energy never synced for this day, so there is no total to compare against.':
      'De rustenergie van deze dag is nooit gesynchroniseerd, dus er is geen totaal om mee te vergelijken.',
    'No energy data for this day.': 'Geen energiegegevens voor deze dag.',
    'Self-reported intake under-reports and resting burn is an estimate, and both errors push the gap the same way — read the direction, not the number. Today is left out: its burn is only the hours elapsed so far.':
      'Wat je zelf aan eten logt valt meestal te laag uit en het verbruik in rust is een schatting, en beide fouten duwen het verschil dezelfde kant op — kijk naar de richting, niet naar het getal. Vandaag telt niet mee: het verbruik telt alleen de uren tot nu toe.',
    "Showing intake only — resting energy hasn't synced for these days, and active energy alone is about a third of the real total, so pairing against it would invent a deficit.":
      'Alleen de inname wordt getoond — de rustenergie van deze dagen is niet gesynchroniseerd, en actieve energie alleen is ongeveer een derde van het echte totaal, dus een vergelijking daarmee zou een tekort verzinnen.',
    'Dimmed days were still being logged.': 'Gedimde dagen werden nog gelogd.',
    'Protein per kg · weekly': 'Eiwit per kg · per week',
    'Average protein intake per kilogram of bodyweight, by week':
      'Gemiddelde eiwitinname per kilogram lichaamsgewicht, per week',
    '· per day': '· per dag',
    '· weight': '· gewicht',
    '{logged} of {total} days logged — a sample, not a summary':
      '{logged} van {total} dagen gelogd — een steekproef, geen samenvatting',
    '{logged} of {total} days logged': '{logged} van {total} dagen gelogd',
    'Shaded band = {low}–{high} g/kg, the usual range for an athlete in training':
      'Gearceerde band = {low}–{high} g/kg, het gebruikelijke bereik voor een sporter in training',
    'Week by week': 'Week voor week',
    'most recent {shown} of {n} weeks': 'laatste {shown} van {n} weken',
    'intake · burn · body · load': 'inname · verbruik · lichaam · belasting',
    'Weekly nutrition, energy balance, body weight and training load':
      'Voeding, energiebalans, lichaamsgewicht en trainingsbelasting per week',
    Logged: 'Gelogd',
    In: 'In', // the same in Dutch
    Out: 'Uit',
    'C / P / F': 'K / E / V',
    Training: 'Training', // the same in Dutch
    'No day this week has both active and resting energy':
      'Geen enkele dag deze week heeft zowel actieve als rustenergie',
    'No day this week has both a complete intake and a complete burn':
      'Geen enkele dag deze week heeft zowel een volledige inname als een volledig verbruik',
    'Averages are per logged day; a low "Logged" count means the week is a sample, not a summary. Self-reported intake usually under-reports — read the trend, not the absolute total. "Out" is active + resting energy, which already includes workout burn.':
      'Gemiddelden zijn per gelogde dag; een laag aantal bij "Gelogd" betekent dat de week een steekproef is, geen samenvatting. Wat je zelf aan eten logt valt meestal te laag uit — kijk naar de trend, niet naar het absolute totaal. "Uit" is actieve + rustenergie, waar het verbruik van trainingen al in zit.',
    Nutrition: 'Voeding',
    'No nutrition data in this range': 'Geen voedingsgegevens in deze periode',
    'Dietary energy and macros sync from HealthKit via the iOS app, written there by whichever food-logging app you use. Nothing has arrived for these dates yet.':
      "Energie uit voeding en macro's komen via de iOS-app uit HealthKit, waar de app waarmee je je eten logt ze neerzet. Voor deze dagen is nog niets binnengekomen.",

    // components/DataCoverageCard.tsx
    'Data received': 'Ontvangen gegevens',
    'Data': 'Gegevens',
    'Latest': 'Laatste',
    'Since': 'Sinds',
    '{n} of {total}': '{n} van {total}',
    'Respiratory rate': 'Ademhaling',
    'Blood oxygen': 'Zuurstof in bloed',
    'Wrist temperature': 'Polstemperatuur',
    'Resting energy': 'Rustenergie',
    'Not received so far: {list}. That is as it should be for anything you do not track.':
      'Tot nu toe niet ontvangen: {list}. Dat klopt voor alles wat je niet bijhoudt.',
    'If something you do track has stopped, look at what the app syncs in its settings, and at what it may read in the Health app on your iPhone.':
      'Komt iets wat je wel bijhoudt niet meer binnen, kijk dan in de instellingen van de app wat hij synchroniseert, en in de Gezondheid-app op je iPhone wat hij mag lezen.',
    'Nothing has arrived yet. Workouts and health data come from the iPhone app once it is connected.':
      'Er is nog niets binnengekomen. Trainingen en gezondheidsgegevens komen uit de iPhone-app zodra die verbonden is.',

    // screens/Welcome.tsx
    Welcome: 'Welkom',
    'getting set up': 'aan de slag',
    'Welcome, {name}': 'Welkom, {name}',
    'Your account is ready. Your training gets here through the iPhone app, and an AI coach can plan with you once it is connected. Each step can also be done later, under Settings.':
      'Je account is klaar. Je trainingen komen hier binnen via de iPhone-app, en een AI-coach kan met je meeplannen zodra hij verbonden is. Elke stap kun je ook later doen, onder Instellingen.',
    '1 · Get the app': '1 · De app downloaden',
    'Loopback for iPhone': 'Loopback voor iPhone',
    'sends your workouts and health data here, and puts planned runs on your Apple Watch':
      'stuurt je trainingen en gezondheidsgegevens hierheen, en zet geplande runs op je Apple Watch',
    'Get the app': 'App downloaden',
    '2 · Connect your phone': '2 · Je telefoon verbinden',
    '3 · Connect your coach': '3 · Je coach verbinden',
    'Go to your dashboard': 'Naar je dashboard',

    // screens/Join.tsx, lib/invite.ts
    'Pick a username.': 'Kies een gebruikersnaam.',
    'A username is at most 32 characters.': 'Een gebruikersnaam is maximaal 32 tekens lang.',
    'Use letters, digits, dots, hyphens or underscores, without spaces.':
      'Gebruik letters, cijfers, punten, streepjes of underscores, zonder spaties.',
    'The password needs at least {n} characters': 'Het wachtwoord moet minstens {n} tekens lang zijn',
    'The two passwords do not match': 'De twee wachtwoorden komen niet overeen',
    'That did not work — is the server reachable?': 'Dat lukte niet — is de server bereikbaar?',
    'This invitation cannot be used': 'Deze uitnodiging kan niet worden gebruikt',
    'The link is incomplete: open it again from the message it came in.':
      'De link is niet compleet: open hem opnieuw vanuit het bericht waarin hij kwam.',
    'This invitation is no longer valid: it was used, withdrawn, or has expired.':
      'Deze uitnodiging is niet meer geldig: ze is gebruikt, ingetrokken of verlopen.',
    'If you already made your account, it is a click away. Otherwise ask whoever invited you for a new link.':
      'Heb je je account al gemaakt, dan ben je met één klik binnen. Vraag anders degene die je uitnodigde om een nieuwe link.',
    'If you already made your account, sign in. Otherwise ask whoever invited you for a new link.':
      'Heb je je account al gemaakt, log dan in. Vraag anders degene die je uitnodigde om een nieuwe link.',
    'Open the dashboard': 'Dashboard openen',
    'The invitation could not be checked': 'De uitnodiging kon niet worden gecontroleerd',
    'Too many attempts from this address. Wait a minute, then try again.':
      'Te veel pogingen vanaf dit adres. Wacht een minuut en probeer het dan opnieuw.',
    'The server did not answer. Check your connection, then try again.':
      'De server gaf geen antwoord. Controleer je verbinding en probeer het dan opnieuw.',
    'Try again': 'Opnieuw proberen',
    'Checking your invitation…': 'Je uitnodiging controleren…',
    '{name} invited you to Loopback': '{name} heeft je uitgenodigd voor Loopback',
    'Pick a username and a password. They are yours: {name} does not see the password.':
      'Kies een gebruikersnaam en een wachtwoord. Ze zijn van jou: {name} ziet het wachtwoord niet.',
    'This browser is signed in as <b>{username}</b>. Making this account signs it in as the new one instead.':
      'Deze browser is ingelogd als <b>{username}</b>. Maak je dit account aan, dan wordt de browser in plaats daarvan met het nieuwe account ingelogd.',
    'Your name': 'Je naam',
    'Password (at least {n} characters)': 'Wachtwoord (minstens {n} tekens)',
    'Making your account…': 'Je account aanmaken…',
    'Make my account': 'Mijn account aanmaken',
    'This invitation works once, until {date}': 'Deze uitnodiging werkt één keer, tot {date}',

    // screens/OAuthConsent.tsx
    'This request is no longer open': 'Dit verzoek staat niet meer open',
    'It has expired or was already answered. Go back to your assistant and connect again.':
      'Het is verlopen of al beantwoord. Ga terug naar je assistent en verbind opnieuw.',
    'Could not load the request. Is the server reachable?':
      'Het verzoek kon niet worden geladen. Is de server bereikbaar?',
    'Sign in as the athlete': 'Inloggen als de sporter',
    'You are signed in as <b>{username}</b>, an admin account. Admins manage members and have no training data, so there is nothing here for {name} to read.':
      'Je bent ingelogd als <b>{username}</b>, een admin account. Admins beheren leden en hebben geen trainingsgegevens, dus er is hier niets voor {name} om te lezen.',
    'Sign out and switch account': 'Uitloggen en van account wisselen',
    'Connect {name} to your coach?': '{name} met je coach verbinden?',
    '<b>{name}</b> is asking to act as your coach, as <b>{user}</b>.':
      '<b>{name}</b> vraagt om namens <b>{user}</b> als je coach op te treden.',
    'Read your workouts, plans and notes, and the health data you share with your coach in the app':
      "Je trainingen, schema's en notities lezen, en de gezondheidsgegevens die je in de app met je coach deelt",
    'Create and change plans, workouts for your watch and notes':
      "Schema's, trainingen voor je horloge en notities maken en wijzigen",
    'It cannot change your password, your tokens or what you share with your coach':
      'Hij kan je wachtwoord, je tokens en wat je met je coach deelt niet wijzigen',
    'Loopback does not know <b>{host}</b> (it calls itself “{name}”). Continue only if this is the app you are setting up.':
      'Loopback kent <b>{host}</b> niet (de app noemt zichzelf “{name}”). Ga alleen verder als dit de app is die je aan het instellen bent.',
    'Loopback does not know <b>{host}</b>. Continue only if this is the app you are setting up.':
      'Loopback kent <b>{host}</b> niet. Ga alleen verder als dit de app is die je aan het instellen bent.',
    'Allow this only if you started it yourself a moment ago. You will be sent back to <b>an app on this computer</b>, and can disconnect it at any time under Settings.':
      'Sta dit alleen toe als je het zelf net hebt gestart. Je gaat daarna terug naar <b>een app op deze computer</b>, en je kunt de verbinding altijd verbreken onder Instellingen.',
    'Allow this only if you started it yourself a moment ago. You will be sent back to <b>{host}</b>, and can disconnect it at any time under Settings.':
      'Sta dit alleen toe als je het zelf net hebt gestart. Je gaat daarna terug naar <b>{host}</b>, en je kunt de verbinding altijd verbreken onder Instellingen.',
    'Something went wrong. Try again.': 'Er ging iets mis. Probeer het opnieuw.',
    'This app asked to be answered at an address Loopback will not open. Nothing was sent.':
      'Deze app wilde antwoord krijgen op een adres dat Loopback niet opent. Er is niets verstuurd.',
    'Returning…': 'Teruggaan…',
    Allow: 'Toestaan',
    '{name} never sees your password': '{name} ziet je wachtwoord nooit',

    // components/ConnectPhoneModal.tsx, lib/phonePairing.ts
    '{device} is connected': '{device} is verbonden',
    'Your phone is connected': 'Je telefoon is verbonden',
    'It is signed in as you and listed under Devices & tokens, where you can remove it again.':
      'Hij is met jouw account ingelogd en staat onder Apparaten en tokens, waar je hem weer kunt verwijderen.',
    'Connect the phone app': 'De app op je telefoon verbinden',
    'Open Loopback on your iPhone, tap <b>Scan QR code</b> on the sign-in screen and point it at this code. It signs the phone in as <b>{name}</b>, with no address or password to type.':
      'Open Loopback op je iPhone, tik op <b>Scan QR-code</b> op het inlogscherm en richt de camera op deze code. De telefoon wordt dan ingelogd als <b>{name}</b>, zonder adres of wachtwoord om te typen.',
    'Open in Loopback on this phone': 'In Loopback openen op deze telefoon',
    'Making a code…': 'Code maken…',
    'This code has expired.': 'Deze code is verlopen.',
    'New code': 'Nieuwe code',
    'No code could be made.': 'Er kon geen code worden gemaakt.',
    'Enter an address below to show the code.': 'Vul hieronder een adres in om de code te tonen.',
    'Works once · expires in {time}': 'Werkt één keer · verloopt over {time}',
    'Server address for the phone': 'Serveradres voor de telefoon',
    Close: 'Sluiten',
    'Enter the address the phone should connect to.': 'Vul het adres in waarmee de telefoon moet verbinden.',
    'Enter the address their device should connect to.': 'Vul het adres in waarmee hun apparaat moet verbinden.',
    'Enter the full address, starting with http:// or https://.':
      'Vul het volledige adres in, beginnend met http:// of https://.',
    'This address only works on this computer. Enter the one the phone can reach: the server’s name or IP address on your network, with the same port.':
      'Dit adres werkt alleen op deze computer. Vul er een in dat de telefoon kan bereiken: de naam of het IP-adres van de server in je netwerk, met dezelfde poort.',
    'This address only works on this computer. Enter the one their device can reach: the server’s name or IP address on your network, with the same port.':
      'Dit adres werkt alleen op deze computer. Vul er een in dat hun apparaat kan bereiken: de naam of het IP-adres van de server in je netwerk, met dezelfde poort.',

    // components/ConnectCoachModal.tsx, lib/coachSetup.ts
    'Preparing…': 'Voorbereiden…',
    Download: 'Downloaden',
    'Connect your coach': 'Je coach verbinden',
    'Let an AI assistant read your training data and plan with you. Pick the app you use.':
      'Laat een AI-assistent je trainingsgegevens lezen en met je meeplannen. Kies de app die je gebruikt.',
    'To sign in, Claude sends you to <code>{host}</code> on port {port}, which is not the address this dashboard is open at. The device you approve on has to be able to reach it.':
      'Om in te loggen stuurt Claude je naar <code>{host}</code> op poort {port}, en dat is niet het adres waarop dit dashboard open staat. Het apparaat waarop je toestemming geeft, moet dat adres kunnen bereiken.',
    'This one can.': 'Dit apparaat kan dat.',
    'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first: on Tailscale, a rule for that address and port.':
      'Dit apparaat kreeg daar zojuist geen antwoord van. Vraag eerst aan wie de server beheert om dit apparaat toegang te geven tot dat adres: bij Tailscale een regel voor dat adres en die poort.',
    'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first.':
      'Dit apparaat kreeg daar zojuist geen antwoord van. Vraag eerst aan wie de server beheert om dit apparaat toegang te geven tot dat adres.',
    'This contains your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.':
      'Hierin staat je token. Je ziet hem <b>alleen deze ene keer</b>; trek hem in onder Apparaten en tokens als hij uitlekt. Wil je nog een app instellen, sluit dit dan en verbind opnieuw: elke app krijgt een eigen token.',
    'This is your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.':
      'Dit is je token. Je ziet hem <b>alleen deze ene keer</b>; trek hem in onder Apparaten en tokens als hij uitlekt. Wil je nog een app instellen, sluit dit dan en verbind opnieuw: elke app krijgt een eigen token.',
    'Nothing to copy but the address: once you approve, the connection appears under Devices & tokens, where you can remove it.':
      'Je hoeft alleen het adres te kopiëren: zodra je toestemming geeft, verschijnt de verbinding onder Apparaten en tokens, waar je die kunt verwijderen.',
    'Copy address': 'Adres kopiëren',
    Copy: 'Kopiëren',
    'Copy config': 'Configuratie kopiëren',
    'This creates a token named <b>{name}</b> and shows the setup for it. The token works for the coach only: it cannot manage your account or your other tokens. The coach connects to <code>{url}</code>, so the app has to be able to reach this address.':
      'Hiermee maak je een token met de naam <b>{name}</b> en zie je de setup ervoor. De token werkt alleen voor de coach: hij kan je account en je andere tokens niet beheren. De coach verbindt met <code>{url}</code>, dus de app moet dit adres kunnen bereiken.',
    'Create token & show setup': 'Token genereren en setup tonen',
    'Select the text to copy': 'Selecteer de tekst om te kopiëren',
    'Claude (web, phone, desktop)': 'Claude (web, telefoon, desktop)',
    'Download the extension and open the file. Claude Desktop shows it with an Install button.':
      'Download de extensie en open het bestand. Claude Desktop toont hem met een knop Install.',
    'Install it. When it asks for settings, the server address is already filled in: paste the token below into Token.':
      'Installeer hem. Vraagt hij om instellingen, dan is het serveradres al ingevuld: plak de token hieronder bij Token.',
    'Start a new chat and ask “What did I run this week?”':
      'Begin een nieuwe chat en vraag “Wat heb ik deze week gelopen?”',
    'Claude Desktop warns that an extension can access your computer, and lists the developer as unknown. That is expected for an extension installed from a file. This one reads no files: it only passes messages between Claude Desktop and this server.':
      'Claude Desktop waarschuwt dat een extensie toegang heeft tot je computer, en noemt de ontwikkelaar onbekend. Dat is normaal voor een extensie die je uit een bestand installeert. Deze leest geen bestanden: hij geeft alleen berichten door tussen Claude Desktop en deze server.',
    'Click “Open in Claude”. Claude shows its “Add custom connector” form with the name and the address below filled in: add it.':
      'Klik op “In Claude openen”. Claude toont zijn formulier “Add custom connector” met de naam en het adres hieronder al ingevuld: voeg hem toe.',
    'If the form does not open, do it by hand: in Claude, Settings → Connectors → “Add custom connector”, and paste the address below.':
      'Opent het formulier niet, doe het dan met de hand: in Claude, Settings → Connectors → “Add custom connector”, en plak het adres hieronder.',
    'Click Connect. Claude sends you to this server to sign in and approve, then back.':
      'Klik op Connect. Claude stuurt je naar deze server om in te loggen en toestemming te geven, en daarna weer terug.',
    'That is all: the coach is now in Claude on the web, in the phone apps and in Claude Desktop.':
      'Dat is alles: de coach zit nu in Claude op het web, in de apps voor je telefoon en in Claude Desktop.',
    'Open in Claude': 'In Claude openen',
    'Claude connects from Anthropic’s servers, so this works only when the address below can be reached from the internet. For a server that is only on your home network or tailnet, pick Claude Desktop, which connects through an extension instead.':
      'Claude verbindt vanaf de servers van Anthropic, dus dit werkt alleen als het adres hieronder vanaf internet bereikbaar is. Voor een server die alleen in je thuisnetwerk of tailnet staat, kies je Claude Desktop, dat via een extensie verbindt.',
    'Run this in a terminal.': 'Voer dit uit in een terminal.',
    'If it says "training" already exists, run "claude mcp remove training --scope user" and try again.':
      'Staat er dat "training" al bestaat, voer dan "claude mcp remove training --scope user" uit en probeer het opnieuw.',
    'Start Claude Code in any folder and ask “What did I run this week?”':
      'Start Claude Code in een willekeurige map en vraag “Wat heb ik deze week gelopen?”',
    'Open ~/.cursor/mcp.json (create it if it doesn’t exist).':
      'Open ~/.cursor/mcp.json (maak het bestand aan als het nog niet bestaat).',
    'Paste the block below. If the file already has "mcpServers", add only the "training" entry inside it.':
      'Plak het blok hieronder. Staat er in het bestand al "mcpServers", voeg dan alleen het onderdeel "training" daarbinnen toe.',
    'Restart Cursor.': 'Herstart Cursor.',
    'Create .vscode/mcp.json in your workspace and paste the block below.':
      'Maak .vscode/mcp.json aan in je workspace en plak het blok hieronder.',
    'VS Code asks for the token the first time the server starts. Paste the token shown underneath.':
      'VS Code vraagt om de token zodra de server voor het eerst start. Plak de token die eronder staat.',
    'Add a streamable-HTTP MCP server in your client with this address and header.':
      'Voeg in je client een streamable-HTTP MCP-server toe met dit adres en deze header.',
    'Clients that run in the cloud can’t reach a server that is only on your private network.':
      'Clients die in de cloud draaien, kunnen een server die alleen in je privénetwerk staat niet bereiken.',

    // components/InviteModal.tsx, lib/reach.ts
    'Invite someone': 'Iemand uitnodigen',
    'You get a link to send them. They pick their own username and password, and are then shown how to connect their phone and their coach. You never see their password.':
      'Je krijgt een link om door te sturen. De ander kiest zelf een gebruikersnaam en wachtwoord, en ziet daarna hoe je een telefoon en een coach verbindt. Jij ziet dat wachtwoord nooit.',
    'Who is it for? (optional)': 'Voor wie is het? (optioneel)',
    'Greets them by name, and tells your invitations apart while they wait.':
      'Zo wordt die persoon met naam begroet, en houd je je uitnodigingen uit elkaar zolang ze openstaan.',
    'Making the link…': 'Link maken…',
    'Make the link': 'Link maken',
    'Invitation for {name}': 'Uitnodiging voor {name}',
    'Invitation link': 'Uitnodigingslink',
    'Send them this link, or let them scan the code with their phone’s camera. It opens a page where they pick a username and a password.':
      'Stuur deze link door, of laat de ander de code scannen met de camera van de telefoon. De link opent een pagina waar die een gebruikersnaam en een wachtwoord kiest.',
    'This is a Tailscale address. Before the link opens for them, they need:':
      'Dit is een Tailscale-adres. Voordat de link bij de ander opent, heeft die nodig:',
    'This is a private address. Before the link opens for them, they need:':
      'Dit is een privéadres. Voordat de link bij de ander opent, heeft die nodig:',
    'Their part of this, written for them:': 'Wat de ander zelf moet doen, voor hen uitgeschreven:',
    'Could not copy': 'Kopiëren mislukt',
    'Copy the link with instructions': 'Link met instructies kopiëren',
    'Enter an address below to show the link to send.':
      'Vul hieronder een adres in om de link te tonen die je verstuurt.',
    'Works once · good until {date}': 'Werkt één keer · geldig tot {date}',
    'Copy link': 'Link kopiëren',
    'Loopback invitation': 'Uitnodiging voor Loopback',
    'Share…': 'Delen…',
    'Server address in the link': 'Serveradres in de link',
    'The link opens this dashboard, so their device has to be able to reach this address. What that takes is listed above.':
      'De link opent dit dashboard, dus het apparaat van de ander moet dit adres kunnen bereiken. Wat daarvoor nodig is, staat hierboven.',
    'The link opens this dashboard, so their device has to be able to reach this address. A public address asks nothing more of them. One that only works on your network or VPN needs their device on it.':
      'De link opent dit dashboard, dus het apparaat van de ander moet dit adres kunnen bereiken. Voor een openbaar adres hoeft die verder niets te doen. Werkt het adres alleen in je netwerk of VPN, dan moet hun apparaat daarop zitten.',
    'The link is shown <b>only now</b>. If it gets lost, withdraw the invitation under Waiting invitations and make a new one. Making your own athlete account? <a>Open the link in this browser</a>.':
      'Je ziet de link <b>alleen nu</b>. Raakt hij kwijt, trek de uitnodiging dan in onder Openstaande uitnodigingen en maak een nieuwe. Maak je je eigen sportersaccount aan? <a>Open de link in deze browser</a>.',
    'Their device on the server’s network, or on a VPN that leads to it.':
      'Hun apparaat in het netwerk van de server, of op een VPN die daar uitkomt.',
    'At home that is your own network. Over a VPN (WireGuard, ZeroTier and the like) it is that VPN set up on each of their devices and switched on, and let through to {host} on port {port}. Anywhere else the link does not open, and their phone cannot reach the server.':
      'Thuis is dat je eigen netwerk. Via een VPN (WireGuard, ZeroTier en dergelijke) is dat die VPN, ingesteld en aangezet op elk van hun apparaten, met doorgang naar {host} op poort {port}. Overal elders opent de link niet, en kan hun telefoon de server niet bereiken.',
    'Tailscale on every device they will use.': 'Tailscale op elk apparaat dat de ander gaat gebruiken.',
    'The phone the app runs on, and whatever opens this link: installed, signed in and switched on.':
      'De telefoon waarop de app draait, en het apparaat dat deze link opent: geïnstalleerd, ingelogd en aangezet.',
    'A place on your tailnet.': 'Een plek op je tailnet.',
    'Invite them on the Users page of the Tailscale admin console, or share the server’s device with them on the Machines page.':
      'Nodig de ander uit op de pagina Users van de admin console van Tailscale, of deel het apparaat van de server met hen op de pagina Machines.',
    'Access to {host} on port {port}.': 'Toegang tot {host} op poort {port}.',
    'A tailnet starts out letting every device reach every other. If yours has rules of its own (Access controls in the admin console), add one for them: being on the tailnet is then not enough.':
      'Een tailnet laat in het begin elk apparaat elk ander bereiken. Heeft het jouwe eigen regels (Access controls in de admin console), voeg er dan een voor hen toe: op het tailnet zitten is dan niet genoeg.',
    'The same access to {host} on port {port}.': 'Dezelfde toegang tot {host} op poort {port}.',
    'An AI coach sends them to that address to sign in and approve it.':
      'Een AI-coach stuurt de ander naar dat adres om in te loggen en toestemming te geven.',
    'This is a Tailscale address, so the phone needs Tailscale installed, signed in and switched on. If the app still cannot connect, whoever runs the tailnet has to allow the phone to reach {host} on port {port}.':
      'Dit is een Tailscale-adres, dus op de telefoon moet Tailscale geïnstalleerd, ingelogd en aangezet zijn. Kan de app dan nog steeds niet verbinden, dan moet wie het tailnet beheert de telefoon toegang geven tot {host} op poort {port}.',
    'This is a private address, so the phone connects only while it is on the server’s network, or on a VPN that leads to it.':
      'Dit is een privéadres, dus de telefoon verbindt alleen zolang hij in het netwerk van de server zit, of op een VPN die daar uitkomt.',
    'The phone connects to this address, so it has to be able to reach it. A public address works from anywhere. One that only works on your network or VPN needs the phone on it.':
      'De telefoon verbindt met dit adres, dus hij moet het kunnen bereiken. Een openbaar adres werkt overal. Werkt het adres alleen in je netwerk of VPN, dan moet de telefoon daarop zitten.',
    'You are invited to Loopback, a training log on a private server.':
      'Je bent uitgenodigd voor Loopback, een trainingslogboek op een privéserver.',
    'The server is on a Tailscale network, so the link only opens once you are on it:':
      'De server staat in een Tailscale-netwerk, dus de link opent pas als jij daar ook op zit:',
    '1. Install Tailscale on your phone, and on your computer if you will use that too.':
      '1. Installeer Tailscale op je telefoon, en op je computer als je die ook gebruikt.',
    '2. Sign in to Tailscale with the account that was invited to the network.':
      '2. Log in bij Tailscale met het account dat voor het netwerk is uitgenodigd.',
    '3. Switch Tailscale on.': '3. Zet Tailscale aan.',
    'The server is on a private network, so the link only opens while your device is on it: the same Wi-Fi as the server, or the VPN you were set up with, switched on.':
      'De server staat in een privénetwerk, dus de link opent alleen zolang je apparaat daarop zit: hetzelfde wifi als de server, of de VPN die voor je is ingesteld, aangezet.',
    'The link works once, until {date}. Open it and pick a username and a password:':
      'De link werkt één keer, tot {date}. Open hem en kies een gebruikersnaam en een wachtwoord:',

    // screens/Users.tsx
    'Create an account by hand': 'Een account met de hand aanmaken',
    'You choose the username and the password and pass them on. An invitation lets someone choose their own; this is for another admin, or an account nobody will open a link for.':
      'Jij kiest de gebruikersnaam en het wachtwoord en geeft ze door. Met een uitnodiging kiest iemand die zelf; dit is voor een andere admin, of voor een account waarvoor niemand een link zal openen.',
    'Display name': 'Weergavenaam',
    Role: 'Rol',
    'Password (min {n} characters)': 'Wachtwoord (min. {n} tekens)',
    'Create account': 'Account aanmaken',
    'Reset password': 'Wachtwoord resetten',
    'Set a new password for <b>{name}</b>. Their devices stay logged in — only the password changes.':
      'Stel een nieuw wachtwoord in voor <b>{name}</b>. Hun apparaten blijven ingelogd — alleen het wachtwoord verandert.',
    'Set password': 'Wachtwoord instellen',
    'No tokens — no device is logged in for this account.':
      'Geen tokens — er is geen apparaat ingelogd op dit account.',
    'Revoke “{name}” for {user}?': '“{name}” van {user} intrekken?',
    'The device using this token stops authenticating immediately. They can log in again on that device to re-add it.':
      'Het apparaat met deze token wordt meteen afgemeld. Door op dat apparaat opnieuw in te loggen, voegen ze het weer toe.',
    'sync {workout} · health {health}': 'sync {workout} · gezondheid {health}',
    recovery: 'herstel',
    body: 'lichaam',
    activity: 'activiteit',
    nutrition: 'voeding',
    'training only': 'alleen training',
    'shares {list}': 'deelt {list}',
    'shares {list} · not reported': 'deelt {list} · niet gemeld',
    'Waiting invitations': 'Openstaande uitnodigingen',
    'For {name}': 'Voor {name}',
    Invitation: 'Uitnodiging',
    'made by {name} {when} · not used yet · good until {date}':
      'gemaakt door {name} {when} · nog niet gebruikt · geldig tot {date}',
    Withdraw: 'Intrekken',
    'Withdraw the invitation for {name}?': 'De uitnodiging voor {name} intrekken?',
    'Withdraw this invitation?': 'Deze uitnodiging intrekken?',
    'Its link stops working at once. Whoever still opens it is told the invitation is no longer valid.':
      'De link werkt meteen niet meer. Wie hem toch nog opent, krijgt te zien dat de uitnodiging niet meer geldig is.',
    'The account is removed, and invitation links this admin made that are still waiting stop working.':
      'Het account wordt verwijderd, en uitnodigingslinks die deze admin maakte en die nog openstaan, werken niet meer.',
    'The account is removed with anything stored for it. It holds no workouts.':
      'Het account wordt verwijderd met alles wat ervoor is opgeslagen. Er staan geen trainingen in.',
    'User management': 'Gebruikersbeheer',
    'household accounts': 'accounts van het huishouden',
    'Household members': 'Leden van het huishouden',
    'Create by hand': 'Met de hand aanmaken',
    'Loading members…': 'Leden laden…',
    Tokens: 'Tokens', // kept in English
    'Last seen': 'Laatst gezien',
    Status: 'Status', // the same in Dutch
    Actions: 'Acties',
    You: 'Jij',
    "Show this member's tokens": 'Tokens van dit lid tonen',
    Active: 'Actief',
    Off: 'Inactief',
    'This account can be looked at and not changed': 'Met dit account kun je alleen kijken, niets wijzigen',
    Deactivate: 'Deactiveren',
    Reactivate: 'Heractiveren',
    'Deactivating a member revokes all their tokens — their devices stop authenticating immediately. A deactivated account keeps its data and can be reactivated, or deleted for good. Nobody can register on their own: an account is made here, or by someone you gave an invitation link.':
      'Als je een lid deactiveert, worden al hun tokens ingetrokken — hun apparaten worden meteen afgemeld. Een gedeactiveerd account houdt zijn gegevens en kan weer worden geactiveerd, of voorgoed worden verwijderd. Niemand kan zichzelf registreren: een account wordt hier gemaakt, of door iemand aan wie je een uitnodigingslink gaf.',
    'Delete {name} for good?': '{name} voorgoed verwijderen?',
    'This cannot be undone. The username <b>{username}</b> becomes free for a new account. Backups made before now still hold the account until they are replaced by newer ones.':
      'Dit kan niet ongedaan worden gemaakt. De gebruikersnaam <b>{username}</b> komt vrij voor een nieuw account. Backups van vóór nu bevatten het account nog, tot ze door nieuwere worden vervangen.',
    'Delete for good': 'Voorgoed verwijderen',
    'Deactivate {name}?': '{name} deactiveren?',
    'All their tokens are revoked — every device stops authenticating immediately. Their data is kept and the account can be reactivated later, or deleted for good.':
      'Al hun tokens worden ingetrokken — elk apparaat wordt meteen afgemeld. Hun gegevens blijven bewaard en het account kan later weer worden geactiveerd, of voorgoed worden verwijderd.',

    // screens/System.tsx
    unknown: 'onbekend',
    admin: 'admin', // kept in English
    '{who} connected a phone with a QR code ({device})': '{who} verbond een telefoon met een QR-code ({device})',
    '{who} connected a phone with a QR code': '{who} verbond een telefoon met een QR-code',
    '{who} signed in ({device})': '{who} logde in ({device})',
    '{who} signed in': '{who} logde in',
    'A QR code for the phone app was refused (expired, used or unknown)':
      'Een QR-code voor de app op de telefoon is geweigerd (verlopen, gebruikt of onbekend)',
    'Failed login for “{who}”': 'Mislukte inlogpoging voor “{who}”',
    'Login rate limit tripped': 'Limiet voor inlogpogingen bereikt',
    'Phone QR code rate limit tripped': 'Limiet voor QR-codes voor de telefoon bereikt',
    'Invitation link rate limit tripped': 'Limiet voor uitnodigingslinks bereikt',
    'Assistant sign-in rate limit tripped': 'Limiet voor inloggen door een assistent bereikt',
    'Sign-in rate limit tripped': 'Limiet voor inloggen bereikt',
    '{who} changed their password': '{who} wijzigde het eigen wachtwoord',
    "{actor} reset {who}'s password": '{actor} resette het wachtwoord van {who}',
    '{who} created token “{name}”': '{who} genereerde token “{name}”',
    '{who} created token': '{who} genereerde een token',
    "{actor} revoked {who}'s token “{name}”": '{actor} trok token “{name}” van {who} in',
    "{actor} revoked {who}'s token": '{actor} trok een token van {who} in',
    '{who} revoked token “{name}”': '{who} trok token “{name}” in',
    '{who} revoked token': '{who} trok een token in',
    '{who} joined with an invitation from {actor}': '{who} kwam erbij via een uitnodiging van {actor}',
    '{actor} created account {who} (admin)': '{actor} maakte account {who} aan (admin)',
    '{actor} created account {who}': '{actor} maakte account {who} aan',
    '{actor} made an invitation link for {name}': '{actor} maakte een uitnodigingslink voor {name}',
    '{actor} made an invitation link': '{actor} maakte een uitnodigingslink',
    '{actor} withdrew an invitation for {name}': '{actor} trok een uitnodiging voor {name} in',
    '{actor} withdrew an invitation': '{actor} trok een uitnodiging in',
    'An invitation link was refused (used, withdrawn, expired or unknown)':
      'Een uitnodigingslink is geweigerd (gebruikt, ingetrokken, verlopen of onbekend)',
    '{actor} deactivated {who}': '{actor} deactiveerde {who}',
    '{actor} reactivated {who}': '{actor} heractiveerde {who}',
    '{actor} deleted account {who} (admin)': '{actor} verwijderde account {who} (admin)',
    '{actor} deleted account {who}': '{actor} verwijderde account {who}',
    '{actor} made {who} read-only': '{actor} zette {who} op alleen kijken',
    '{actor} let {who} make changes again': '{actor} liet {who} weer wijzigingen maken',
    'First-run setup — admin account “{who}” created': 'Eerste setup — admin account “{who}” aangemaakt',
    "{who}'s coach token “{name}” was refused outside the coach ({what})":
      'Coachtoken “{name}” van {who} is buiten de coach geweigerd ({what})',
    "{who}'s coach token “{name}” was refused outside the coach":
      'Coachtoken “{name}” van {who} is buiten de coach geweigerd',
    "{who}'s coach token was refused outside the coach ({what})":
      'Een coachtoken van {who} is buiten de coach geweigerd ({what})',
    "{who}'s coach token was refused outside the coach": 'Een coachtoken van {who} is buiten de coach geweigerd',
    "{who}'s token “{name}” rejected — expired": 'Token “{name}” van {who} geweigerd — verlopen',
    "{who}'s token rejected — expired": 'Token van {who} geweigerd — verlopen',
    "{who}'s token “{name}” rejected — account inactive": 'Token “{name}” van {who} geweigerd — account inactief',
    "{who}'s token rejected — account inactive": 'Token van {who} geweigerd — account inactief',
    'Rejected unknown token (…{hint})': 'Onbekende token geweigerd (…{hint})',
    'Rejected unknown token': 'Onbekende token geweigerd',
    'backups · database · auth activity': 'backups · database · inlogactiviteit',
    'Loading system status…': 'Systeemstatus laden…',
    'Database backup': 'Databasebackup',
    'none found': 'geen gevonden',
    "no dumps in the mounted backup directory — see the README's Backups section":
      'geen dumps in de gekoppelde backupmap — zie het onderdeel Backups in de README',
    'Backing up…': 'Backup maken…',
    'Back up now': 'Backup maken',
    Database: 'Database', // the same in Dutch
    'v{version} · migration {migration}': 'v{version} · migratie {migration}',
    'Auth activity': 'Inlogactiviteit',
    'Loading activity…': 'Activiteit laden…',
    'No auth events recorded yet.': 'Nog geen inloggebeurtenissen vastgelegd.',
    'from {ip}': 'vanaf {ip}',

    // lib/api.ts
    Unauthorized: 'Geen toegang',
    'Request failed ({status})': 'Verzoek mislukt ({status})',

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
    upcoming: 'komend',
    abandoned: 'gestopt',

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
    routine: 'routine',
    strength: 'kracht',
    'watch queue': 'wachtrij voor het horloge',

    // components/WorkoutExtras.tsx and lib/workoutExtras.ts
    'At the end': 'Aan het eind',
    'After 1 minute': 'Na 1 minuut',
    'After 2 minutes': 'Na 2 minuten',
    'Heart rate after the workout': 'Hartslag na de training',
    'Apple Health’s estimate for this workout': 'Schatting van Apple Health bij deze training',
    Shoes: 'Schoenen',
    '{distance} in total': '{distance} in totaal',
    'Taken during the workout': 'Genomen tijdens de training',
    '{n} g carbs': '{n} g koolhydraten',
    '{n} mg caffeine': '{n} mg cafeïne',
    'at {distance}': 'op {distance}',

    // screens/Queue.tsx
    'Too busy': 'Te druk',
    Sick: 'Ziek',
    Injured: 'Geblesseerd',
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
    'Matched the watch’s estimate.': 'Gelijk aan de schatting van je horloge.',
    Effort: 'Inspanning',
    'ACTUAL /10': 'WERKELIJK /10',
    'ESTIMATED /10': 'GESCHAT /10',
    'Watch estimate': 'Schatting van je horloge',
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
    'Elevation gain': 'Hoogtemeters',
    Energy: 'Energie',
    'No heart-rate samples recorded for this session.': 'Voor deze sessie is geen hartslag opgenomen.',
    Route: 'Route',
    'GPS · {n} points · OSM tiles': 'GPS · {n} punten · OSM-kaart',
    'Raw metadata JSON': 'Ruwe metadata (JSON)',
    'Delete workout': 'Training verwijderen',
    'Delete this workout?': 'Deze training verwijderen?',
    'This permanently removes the workout and all its samples from the server. The copy in Apple Health is not affected.':
      'Hiermee verwijder je de training en al haar metingen voorgoed van de server. De kopie in Apple Health blijft staan.',

    // components/StepResults.tsx and lib/workoutSteps.ts
    'Step by step': 'Stap voor stap',
    Step: 'Stap',
    Pace: 'Tempo',
    'In small under each step, its pace or its heart rate is what was planned.':
      'In het klein onder een stap, het tempo of de hartslag staat wat er gepland was.',
    'Pace over a short rep comes from GPS and can be several seconds off, so look at the reps together.':
      'Het tempo over een korte herhaling komt van GPS en kan er een paar seconden naast zitten, dus kijk naar de herhalingen samen.',
    'Heart rate trails the effort, so it is only held against its target on steps of 5 minutes or more.':
      'Je hartslag loopt achter op de inspanning, dus die wordt alleen bij stappen van 5 minuten of langer naast het doel gelegd.',
    'Rep {n} of {total}': 'Herhaling {n} van {total}',
    'Step {n}': 'Stap {n}',
    'Zone {n}': 'Zone {n}',
    'Not run': 'Niet gelopen',
    'On target': 'Op doel',
    Faster: 'Sneller',
    Slower: 'Langzamer',
    'Heart rate lower': 'Hartslag lager',
    'Heart rate higher': 'Hartslag hoger',
    'Cut short': 'Ingekort',
    'The planned session was changed and this run may have followed the earlier version, so the steps are shown as the watch recorded them.':
      'De geplande sessie is gewijzigd en deze run volgde misschien nog de vorige versie, dus de stappen staan hier zoals het horloge ze heeft opgenomen.',
    'The planned session is no longer there, so the steps are shown as the watch recorded them.':
      'De geplande sessie bestaat niet meer, dus de stappen staan hier zoals het horloge ze heeft opgenomen.',
    'These steps do not fit the planned session, so they are shown as the watch recorded them.':
      'Deze stappen passen niet bij de geplande sessie, dus ze staan hier zoals het horloge ze heeft opgenomen.',

    // screens/Workouts.tsx
    'Has an analysis from your coach': 'Met een analyse van je coach',
    'This month': 'Deze maand',
    'Run distance': 'Afstand gelopen',
    'Avg run pace': 'Gem. looptempo',
    'all activity types': 'alle soorten activiteit',
    'No workouts of this type': 'Geen trainingen van dit type',
    All: 'Alle',
    'Loading workouts…': 'Trainingen laden…',
    'No workouts yet': 'Nog geen trainingen',
    'Workouts arrive automatically once the iOS app is installed and connected — every HealthKit session (Apple Watch, Strava, Hevy, Garmin, Bend) syncs here.':
      'Trainingen komen vanzelf binnen zodra de iOS-app is geïnstalleerd en verbonden — elke sessie uit HealthKit (Apple Watch, Strava, Hevy, Garmin, Bend) komt hier terecht.',
    Activity: 'Activiteit',
    Date: 'Datum',
    Source: 'Bron',
    'Loading…': 'Laden…',

    // components/ImportWorkoutsModal.tsx, and the names of what it imports
    Added: 'Toegevoegd',
    'Already there': 'Staat er al',
    'Already there, route and splits added': 'Stond er al, route en tussentijden toegevoegd',
    'What kind of workout is this?': 'Wat voor training is dit?',
    'This file is larger than 16 MB. Unpack it and choose the files in it.':
      'Dit bestand is groter dan 16 MB. Pak het uit en kies de bestanden die erin zitten.',
    'The file could not be sent. Try again.': 'Het bestand kon niet worden verstuurd. Probeer het opnieuw.',
    'Import workouts': 'Trainingen importeren',
    'From FIT or GPX files, which Garmin, Strava, Wahoo, Coros and most other apps can export. Choose as many as you like. A workout that is here already is not added again.':
      'Uit FIT- of GPX-bestanden, die Garmin, Strava, Wahoo, Coros en de meeste andere apps kunnen exporteren. Kies er zoveel als je wilt. Een training die er al staat, wordt niet nog eens toegevoegd.',
    'Choose files': 'Bestanden kiezen',
    'Waiting…': 'Wachten…',
    'Reading…': 'Lezen…',
    'Importing {n} of {total}': '{n} van {total} importeren',
    Finished: 'Klaar',
    'Some files do not say what kind of workout they are. They are:':
      'In sommige bestanden staat niet wat voor training het is. Het is:',
    Import: 'Importeren',
    Stop: 'Stoppen',
    'Choose more files': 'Meer bestanden kiezen',
    Hiking: 'Wandeltocht',
    Swimming: 'Zwemmen',
    'Imported file': 'Geïmporteerd bestand',
    'No iPhone? Import FIT or GPX files with the button above.':
      'Geen iPhone? Importeer FIT- of GPX-bestanden met de knop hierboven.',

    // components/GarminCard.tsx
    'Other watches': 'Andere horloges',
    'The last 30 days': 'De laatste 30 dagen',
    'The last year': 'Het laatste jaar',
    Everything: 'Alles',
    'Connect Garmin Connect': 'Garmin Connect koppelen',
    'Open Personal API Token in Garmin Connect': 'Open Personal API Token in Garmin Connect',
    'Make a key there and copy it. Choose how long it works; after that you need a new one.':
      'Maak daar een sleutel en kopieer hem. Kies hoelang hij werkt; daarna heb je een nieuwe nodig.',
    'Paste it here.': 'Plak hem hier.',
    'Fetching your data… {added}': 'Je gegevens ophalen… {added}',
    'Health data from Garmin': 'Gezondheidsgegevens van Garmin',
    'sleep, heart rate, steps, weight and food · leave this off if the iPhone app sends them': 'slaap, hartslag, stappen, gewicht en voeding · laat dit uit als de iPhone-app ze stuurt',
    On: 'Actief',
    'Garmin key': 'Garmin-sleutel',
    'Workouts to bring in': 'Trainingen om op te halen',
    'Garmin gives this key to you alone, for your own use. This server keeps it to fetch your data from Garmin, and whoever runs the server can read it.':
      'Garmin geeft deze sleutel alleen aan jou, voor eigen gebruik. Deze server bewaart hem om je gegevens bij Garmin op te halen, en wie de server beheert kan hem lezen.',
    'Checking…': 'Controleren…',
    'Garmin no longer accepts the key. Make a new one to go on.':
      'Garmin accepteert de sleutel niet meer. Maak een nieuwe om verder te gaan.',
    'Garmin could not be reached. Trying again later.': 'Garmin was niet bereikbaar. Later nog een poging.',
    'Fetching workouts… {added}': 'Trainingen ophalen… {added}',
    'Last checked {when} · {added}': 'Laatst gekeken {when} · {added}',
    Beta: 'Bèta',
    'for a Garmin watch: your workouts come in by themselves':
      'voor een Garmin-horloge: je trainingen komen vanzelf binnen',
    'Enter a new key': 'Nieuwe sleutel invoeren',
    'Check now': 'Nu kijken',
    Disconnect: 'Ontkoppelen',
    'Disconnect Garmin Connect?': 'Garmin Connect ontkoppelen?',
    'The server forgets your key and stops fetching. What is here stays. You can also delete the key in Garmin Connect.':
      'De server vergeet je sleutel en haalt niets meer op. Wat er al staat, blijft. Je kunt de sleutel ook in Garmin Connect verwijderen.',

    // components/ChunkBoundary.tsx
    'This part of the dashboard could not be loaded': 'Dit deel van het dashboard kon niet worden geladen',
    'The server may be out of reach for a moment.': 'Misschien is de server even niet bereikbaar.',
    'Reload the page': 'Pagina opnieuw laden',
    'Load more': 'Meer laden',

    // components/AppearanceCard.tsx, in the phone app's words
    Appearance: 'Weergave',
    'Light and dark': 'Licht en donker',
    'kept in this browser · the phone app has its own': 'bewaard in deze browser · de app op je telefoon heeft een eigen weergave',
    Light: 'Licht',
    Dark: 'Donker',
    Theme: 'Thema',
    'Wild Rose': 'Wilde roos',
    Sea: 'Zee',
    Dusk: 'Schemering',
    Ink: 'Inkt',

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

    // components/DataExportCard.tsx, and its line on screens/System.tsx
    'Your data': 'Jouw gegevens',
    'Download my data': 'Mijn gegevens downloaden',
    'a zip with your workouts, routes, health data, plans and notes, in formats other programs can read':
      "een zip met je trainingen, routes, gezondheidsgegevens, schema's en notities, in formaten die andere programma's kunnen lezen",
    '{size} received · keep this page open until it is done': '{size} ontvangen · houd deze pagina open tot het klaar is',
    'Done: {size}, with your other downloads.': 'Klaar: {size}, bij je andere downloads.',
    'The file shows where you live: your GPS routes are in it, next to your health history, and it is not encrypted. Keep it somewhere private.':
      'Het bestand laat zien waar je woont: je gps-routes staan erin, naast je gezondheidsgeschiedenis, en het is niet versleuteld. Bewaar het op een plek waar alleen jij bij kunt.',
    'That was a lot of downloads in a short time. Try again in ten minutes.':
      'Dat waren veel downloads in korte tijd. Probeer het over tien minuten opnieuw.',
    'The download broke off and nothing was saved. Try again.':
      'De download is afgebroken en er is niets opgeslagen. Probeer het opnieuw.',
    'Data download rate limit tripped': 'Limiet voor het downloaden van gegevens bereikt',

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

    // components/PlanSummary.tsx, lib/planSummary.ts
    'Extra workouts': 'Extra trainingen',
    'Distance per week · {unit}': 'Afstand per week · {unit}',
    'Time per week': 'Tijd per week',
    'Week {n}': 'Week {n}', // the same
    'Longest workout': 'Langste training',
    'Distance in a week': 'Afstand in een week',
    Progress: 'Voortgang',
    'Start is the first week with a workout and end the last full week. VO2 max is the first and last reading, resting heart rate the average of the first and last seven days.':
      'Begin is de eerste week met een training en eind de laatste volle week. VO2 max is de eerste en de laatste meting, rusthartslag het gemiddelde van de eerste en de laatste zeven dagen.',
    Injury: 'Blessure',
    Illness: 'Ziekte',
    'still going on': 'nog bezig',
    'What became of the goals': 'Wat er van de doelen is gekomen',
    'Your wrap-up': 'Jouw afsluiting',
    'How it went': 'Hoe het ging',
    'Stopped early: it was planned to run until {date}.': 'Eerder gestopt: het zou lopen tot {date}.',
    'No workouts were recorded in the days of this plan.':
      'In de dagen van dit schema zijn geen trainingen vastgelegd.',
    Setbacks: 'Tegenslagen',
    'Your coach has not written a review of this plan. Ask them to look back on it with you and save one.':
      'Je coach heeft nog geen terugblik op dit schema geschreven. Vraag je coach om er samen op terug te kijken en een terugblik op te slaan.',
    'Coach’s review': 'Terugblik van je coach',
    'Remove this review?': 'Deze terugblik verwijderen?',
    'This takes your coach’s review off this plan, here and in the phone app, with what it says about the goals. The plan itself stays as it is, and your coach can write a new one.':
      'Hiermee haal je de terugblik van je coach van dit schema af, hier en in de app op je telefoon, met wat erin staat over de doelen. Het schema zelf blijft zoals het is, en je coach kan een nieuwe terugblik schrijven.',
    'Workouts in a week': 'Trainingen in een week',
    'Reached in week {week} · best {best}': 'Gehaald in week {week} · beste {best}',
    'Best {best}, in week {week}': 'Beste {best}, in week {week}',

    // the Garmin watch: components/ConnectGarminWatchModal.tsx, lib/garminWatch.ts
    'A Garmin watch only connects to an address that starts with https://. Enter one, or set up HTTPS for this server first.': "Een Garmin-horloge verbindt alleen met een adres dat met https:// begint. Vul zo'n adres in, of stel eerst HTTPS in voor deze server.",
    'This address only works on your own network or VPN, so the phone has to be on it. Whether Garmin Connect then reaches the server has not been tested; a public address is the safer choice.': 'Dit adres werkt alleen in je eigen netwerk of VPN, dus de telefoon moet daarop zitten. Of Garmin Connect de server dan bereikt, is niet getest; een openbaar adres is de veiligere keuze.',
    'The watch reaches the server through Garmin Connect on your phone, so the phone has to be able to open this address.': 'Het horloge bereikt de server via Garmin Connect op je telefoon, dus de telefoon moet dit adres kunnen openen.',
    'Connect a Garmin watch': 'Een Garmin-horloge verbinden',
    'The Loopback app on the watch shows your planned sessions from yesterday to a week ahead, and you open one there to train with it. It is a beta: it has not been tried on every watch.': 'De Loopback-app op het horloge toont je geplande sessies van gisteren tot een week vooruit, en je opent er daar een om mee te trainen. Het is een bèta: hij is niet op elk horloge geprobeerd.',
    'Install the Loopback app on your watch.': 'Installeer de Loopback-app op je horloge.',
    'Open the settings of that app in Garmin Connect on your phone.': 'Open de instellingen van die app in Garmin Connect op je telefoon.',
    'Copy the server address and the watch token into them, and save.': 'Kopieer het serveradres en de horlogetoken daarheen en sla op.',
    'Server address': 'Serveradres',
    'Watch token': 'Horlogetoken',
    'It is shown <b>only this once</b>. Revoke it under Devices & tokens to disconnect the watch.': 'Je ziet hem <b>alleen deze ene keer</b>. Trek hem in onder Apparaten en tokens om het horloge los te koppelen.',
    'This creates a token for the watch. It can read your planned sessions and nothing else. You type it into Garmin Connect, so Garmin stores it with the settings of the app.': 'Dit maakt een token voor het horloge. Die kan je geplande sessies lezen en verder niets. Je vult hem in Garmin Connect in, dus Garmin bewaart hem bij de instellingen van de app.',
    Beta: 'Bèta',
    'optional · your planned sessions in the Loopback app on the watch': 'optioneel · je geplande sessies in de Loopback-app op het horloge',
    'Garmin watch': 'Garmin-horloge',
    'Can read your planned sessions and nothing else.': 'Kan je geplande sessies lezen en verder niets.',
    'Watch only': 'Alleen horloge',
    "{who}'s watch token “{name}” was refused outside the watch app ({what})": 'Horlogetoken “{name}” van {who} is buiten de horloge-app geweigerd ({what})',
  },
  contexts: {
    // A reason, on the queue's feedback and on a workout's page: "Anders".
    reason: { Other: 'Anders' },
    // An app among the assistants to connect: "Andere". Upcoming plans, all
    // notes and an unknown migration read as they do in `strings`.
    app: { Other: 'Andere' },
    // What became of a plan's goal.
    goal: { Met: 'Gehaald', 'Partly met': 'Deels gehaald', Missed: 'Niet gehaald' },
    // Columns of the Progress table: a figure at the start, at its best, at the end.
    progress: { Start: 'Begin', Best: 'Beste', End: 'Eind' },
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
    // components/GarminCard.tsx
    '{n} workout so far': { one: '{n} training tot nu toe', other: '{n} trainingen tot nu toe' },
    // screens/Settings.tsx
    '{n} active token': { one: '{n} actieve token', other: '{n} actieve tokens' },
    // screens/WorkoutDetail.tsx
    'Harder than the watch estimated ({n} point).': {
      one: 'Zwaarder dan je horloge schatte ({n} punt).',
      other: 'Zwaarder dan je horloge schatte ({n} punten).',
    },
    'Easier than the watch estimated ({n} point).': {
      one: 'Lichter dan je horloge schatte ({n} punt).',
      other: 'Lichter dan je horloge schatte ({n} punten).',
    },
    // screens/Workouts.tsx
    '{n} workout': { one: '{n} training', other: '{n} trainingen' },
    // components/NutritionCards.tsx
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
    // components/NutritionCards.tsx
    'Daily macronutrient grams for the last {n} logged day': {
      one: 'Gram macronutriënten voor {n} gelogde dag',
      other: 'Gram macronutriënten per dag voor de laatste {n} gelogde dagen',
    },
    '{balance} kcal/day over {n} paired day': {
      one: '{balance} kcal/dag over {n} vergeleken dag',
      other: '{balance} kcal/dag over {n} vergeleken dagen',
    },
    '{active} active + {resting} resting, over {n} day': {
      one: '{active} actief + {resting} in rust, over {n} dag',
      other: '{active} actief + {resting} in rust, over {n} dagen',
    },
    'Averaged over the {n} day with both a complete intake and a complete burn': {
      one: 'Gemiddelde over {n} dag met zowel een volledige inname als een volledig verbruik',
      other: 'Gemiddelde over de {n} dagen met zowel een volledige inname als een volledig verbruik',
    },
    // screens/Health.tsx
    '{n} night recorded': { one: '{n} nacht vastgelegd', other: '{n} nachten vastgelegd' },
    'Stages from {n} night': { one: 'Slaapfases van {n} nacht', other: 'Slaapfases van {n} nachten' },
    // components/SleepTimesChart.tsx
    'Usually asleep at {asleep} (± {asleepSpread} min) and awake at {awake} (± {awakeSpread} min), over {n} night.':
      {
        one: 'Meestal in slaap om {asleep} (± {asleepSpread} min) en wakker om {awake} (± {awakeSpread} min), over {n} nacht.',
        other: 'Meestal in slaap om {asleep} (± {asleepSpread} min) en wakker om {awake} (± {awakeSpread} min), over {n} nachten.',
      },
    '{n} day recorded': { one: '{n} dag vastgelegd', other: '{n} dagen vastgelegd' },
    '{n} day of metrics in range': { one: '{n} dag met metingen', other: '{n} dagen met metingen' },
    // screens/Notes.tsx
    '{n} active · what your coach remembers': {
      one: '{n} actief · wat je coach onthoudt',
      other: '{n} actief · wat je coach onthoudt',
    },
    // screens/PlanDetail.tsx
    '{n} finding': { one: '{n} bevinding', other: '{n} bevindingen' },
    // screens/Plans.tsx
    '{n} active': { one: '{n} actief', other: '{n} actief' },
    // screens/PlanDetail.tsx
    '{n} hard': { one: '{n} zwaar', other: '{n} zwaar' },
    '{n} critical · {total} total': { one: '{n} kritiek · {total} totaal', other: '{n} kritiek · {total} totaal' },
    '{n} scheduled': { one: '{n} gepland', other: '{n} gepland' },
    // screens/Notes.tsx
    'Summary · {n} left': { one: 'Samenvatting · nog {n} teken', other: 'Samenvatting · nog {n} tekens' },
    // screens/Plans.tsx
    '{n} future': { one: '{n} komend', other: '{n} komende' },
    '{n} plan': { one: '{n} schema', other: "{n} schema's" },
    // screens/System.tsx
    '{actor} deleted account {who} (admin) and its {count} workout': {
      one: '{actor} verwijderde account {who} (admin) met {count} training',
      other: '{actor} verwijderde account {who} (admin) met {count} trainingen',
    },
    '{actor} deleted account {who} and its {count} workout': {
      one: '{actor} verwijderde account {who} met {count} training',
      other: '{actor} verwijderde account {who} met {count} trainingen',
    },
    '{n} kept': { one: '{n} bewaard', other: '{n} bewaard' },
    '{n} health day': { one: '{n} gezondheidsdag', other: '{n} gezondheidsdagen' },
    '{n} user': { one: '{n} gebruiker', other: '{n} gebruikers' },
    // screens/Users.tsx
    'The account is removed with everything stored for it: {count} workout, health data, plans, notes, shoes and settings.':
      {
        one:
          "Het account wordt verwijderd met alles wat ervoor is opgeslagen: {count} training, gezondheidsgegevens, schema's, notities, schoenen en instellingen.",
        other:
          "Het account wordt verwijderd met alles wat ervoor is opgeslagen: {count} trainingen, gezondheidsgegevens, schema's, notities, schoenen en instellingen.",
      },
    // components/PlanSummary.tsx, lib/planSummary.ts
    '{n} star out of 5': { one: '{n} van de 5 sterren', other: '{n} van de 5 sterren' },
    '{n} week': { one: '{n} week', other: '{n} weken' },
  },
}
