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

    // screens/Settings.tsx (the language picker only, so far)
    Language: 'Taal',
    'Dashboard language': 'Taal van het dashboard',
    'kept in this browser · the phone app follows iOS': 'bewaard in deze browser · de app op je telefoon volgt iOS',
    Automatic: 'Automatisch',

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
  },
  plurals: {
    '{n} run without GPS splits is not counted.': {
      one: '{n} run zonder tussentijden telt niet mee.',
      other: '{n} runs zonder tussentijden tellen niet mee.',
    },
  },
}
