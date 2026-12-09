import type { Catalog } from '../i18n'

/**
 * Portuguese (Portugal). English text → Portuguese; anything missing shows in
 * English. `npm run i18n` lists what is missing and what is no longer used.
 *
 * Style: impersonal wherever possible ("Guardar", "Iniciar sessão"), "tu"
 * where a sentence needs a person. Names stay as they are: Loopback, Apple
 * Health, Hevy, Claude, ChatGPT.
 */
export const ptPT: Catalog = {
  strings: {
    // lib/format.ts
    never: 'nunca',
    now: 'agora',
    '{n}m ago': 'há {n} min',
    '{n}h ago': 'há {n} h',
    '{n}d ago': 'há {n} d',

    // screens/Login.tsx
    'SELF-HOSTED TRAINING': 'TREINO EM SERVIDOR PRÓPRIO',
    'Invalid username or password': 'Utilizador ou palavra-passe inválidos',
    'Too many attempts — wait a minute and try again':
      'Demasiadas tentativas — é preciso esperar um minuto antes de tentar de novo',
    'Pick a username': 'Falta escolher um nome de utilizador',
    'Password must be at least 8 characters': 'A palavra-passe tem de ter pelo menos 8 caracteres',
    'Passwords do not match': 'As palavras-passe não coincidem',
    'Setup is already complete — sign in instead': 'A configuração já foi concluída — basta iniciar sessão',
    'Setup failed — is the server reachable?': 'A configuração falhou — o servidor está acessível?',
    'Create your admin account': 'Criar a conta de administrador',
    'Fresh install — this account manages members and settings. Athletes, yourself included, get their own account from an invitation link you make afterwards.':
      'Instalação nova — esta conta gere os membros e as definições. Os atletas, incluindo quem está a instalar, recebem a sua própria conta através de um link de convite criado depois.',
    Username: 'Nome de utilizador',
    'Display name (optional)': 'Nome a apresentar (opcional)',
    Password: 'Palavra-passe',
    'Confirm password': 'Confirmar a palavra-passe',
    'Creating account…': 'A criar a conta…',
    'Create admin account': 'Criar conta de administrador',
    'This screen closes for good once the admin account exists':
      'Este ecrã fecha de vez assim que a conta de administrador existir',
    'Signing in…': 'A iniciar sessão…',
    'Sign in': 'Iniciar sessão',
    'New here? Ask your household admin for an invitation link':
      'Primeira vez aqui? O link de convite pede-se ao administrador do agregado',

    // screens/Settings.tsx (the language picker only, so far)
    Language: 'Idioma',
    'Dashboard language': 'Idioma do dashboard',
    'kept in this browser · the phone app follows iOS': 'guardado neste browser · a app do telemóvel segue o iOS',
    Automatic: 'Automático',
  },
}
