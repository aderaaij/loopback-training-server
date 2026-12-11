import type { Catalog } from '../i18n'

/**
 * Dutch. English text → Dutch; anything missing shows in English.
 * `npm run i18n` lists what is missing and what is no longer used.
 *
 * Style: "je", never "u". Where Dutch speakers use the English word it stays
 * English and is written the English way: dashboard, admin, admin account,
 * setup, token, server, self-hosted. The phone app's Dutch is the reference
 * for words both share ("Inloggen"). Names stay as they are: Loopback, Apple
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

    // screens/WorkoutDetail.tsx (the coach's analysis only, so far)
    'Coach’s analysis': 'Analyse van je coach',
    'Written {date}': 'Geschreven op {date}',
    'Updated {date}': 'Bijgewerkt op {date}',
    Remove: 'Verwijderen',
    'Remove this analysis?': 'Deze analyse verwijderen?',
    'This takes your coach’s analysis off this workout, here and in the phone app. The workout itself stays as it is, and your coach can write a new one.':
      'Hiermee haal je de analyse van je coach van deze training af, hier en in de app op je telefoon. De training zelf blijft zoals hij is, en je coach kan een nieuwe analyse schrijven.',

    // screens/Workouts.tsx (the mark for an analysis only, so far)
    'Has an analysis from your coach': 'Met een analyse van je coach',

    // screens/Settings.tsx (the language picker and the time zone, so far)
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
  plurals: {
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
