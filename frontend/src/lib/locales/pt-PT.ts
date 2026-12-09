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

    // screens/Settings.tsx
    Language: 'Idioma',
    'Dashboard language': 'Idioma do dashboard',
    'kept in this browser · the phone app follows iOS': 'guardado neste browser · a app do telemóvel segue o iOS',
    Automatic: 'Automático',
    Settings: 'Definições',
    Profile: 'Perfil',
    Admin: 'Administrador',
    Member: 'Membro',
    'Change password': 'Alterar palavra-passe',
    Units: 'Unidades',
    'Distance, pace & weight': 'Distância, ritmo e peso',
    '{units} · also used by the app and your coach': '{units} · também usadas pela app e pelo treinador',
    'miles, min/mi, lb': 'milhas, min/mi, lb',
    'kilometers, min/km, kg': 'quilómetros, min/km, kg',
    Metric: 'Métrico',
    Imperial: 'Imperial',
    Calendar: 'Calendário',
    'Week starts on': 'Início da semana',
    'first day of the week on the calendar': 'primeiro dia da semana no calendário',
    Monday: 'Segunda',
    Sunday: 'Domingo',
    'Phone app': 'App do telemóvel',
    'AI coach': 'Treinador de IA',
    'Devices & tokens': 'Dispositivos e tokens',
    'New token': 'Novo token',
    'Loading tokens…': 'A carregar os tokens…',
    'Unnamed token': 'Token sem nome',
    'This device': 'Este dispositivo',
    'Coach only': 'Só treinador',
    'Works for the coach only: it cannot manage your account, your tokens or what you share.':
      'Só serve para o treinador: não pode gerir a conta, os tokens nem o que é partilhado.',
    'created {date}': 'criado a {date}',
    'last used {when}': 'último uso: {when}',
    'expired {date}': 'expirou a {date}',
    'expires {date}': 'expira a {date}',
    'no expiry': 'sem validade',
    'Log out': 'Terminar sessão',
    Remove: 'Remover',
    Revoke: 'Revogar',
    'Log out · revoke this session': 'Terminar sessão · revogar esta sessão',
    'Revoke “{name}”?': 'Revogar “{name}”?',
    'this token': 'este token',
    'The device using this token stops authenticating immediately. It can be re-added by logging in again on that device.':
      'O dispositivo que usa este token deixa de conseguir autenticar-se de imediato. Volta a ficar ligado ao iniciar sessão de novo nesse dispositivo.',
    'Log out?': 'Terminar sessão?',
    "This revokes the web dashboard's token on the server and clears it from this browser.":
      'Isto revoga o token do dashboard no servidor e apaga-o deste browser.',
    // Settings: change password
    'Password changed': 'Palavra-passe alterada',
    'No other sessions existed. This device stays logged in.':
      'Não havia outras sessões. Este dispositivo mantém a sessão iniciada.',
    Done: 'Concluído',
    'Changing it signs out every other session; this device stays logged in.':
      'A alteração termina todas as outras sessões; este dispositivo mantém a sessão iniciada.',
    'Current password': 'Palavra-passe atual',
    'New password (min {n} characters)': 'Nova palavra-passe (mínimo de {n} caracteres)',
    'Confirm new password': 'Confirmar a nova palavra-passe',
    "Passwords don't match.": 'As palavras-passe não coincidem.',
    'Saving…': 'A guardar…',
    // Settings: new token
    'Token created': 'Token criado',
    "Copy it now — it's shown <b>only this once</b> and can't be retrieved later. Use it as <code>Authorization: Bearer …</code>":
      'É preciso copiá-lo agora — é mostrado <b>só desta vez</b> e não pode ser recuperado depois. Usa-se como <code>Authorization: Bearer …</code>',
    Copied: 'Copiado',
    'Copy token': 'Copiar token',
    'For a script or integration of your own. It can do everything you can, so for an AI assistant use <b>Connect</b> instead: that token works for the coach only.':
      'Para um script ou uma integração própria. Pode fazer tudo o que a conta pode; para um assistente de IA é melhor usar <b>Ligar</b>: esse token só serve para o treinador.',
    Name: 'Nome',
    'My script': 'O meu script',
    Expires: 'Expira',
    Never: 'Nunca',
    '30 days': '30 dias',
    '90 days': '90 dias',
    '1 year': '1 ano',
    'Creating…': 'A criar…',
    'Create token': 'Criar token',

    // components/ConnectCards.tsx
    'Connect the iPhone app': 'Ligar a app do iPhone',
    "scan a QR code with the app instead of typing this server's address and your password":
      'ler um código QR com a app em vez de escrever o endereço do servidor e a palavra-passe',
    'Connect this phone': 'Ligar este telemóvel',
    'Show QR code': 'Mostrar código QR',
    'Connect Claude or another assistant': 'Ligar o Claude ou outro assistente',
    'an extension for Claude Desktop, ready-to-paste setup for Claude Code, Cursor and VS Code':
      'uma extensão para o Claude Desktop e configuração pronta a colar para o Claude Code, o Cursor e o VS Code',
    Connect: 'Ligar',

    // components/Layout.tsx
    Overview: 'Resumo',
    Workouts: 'Treinos',
    Plans: 'Planos',
    Notes: 'Notas',
    Health: 'Saúde',
    Queue: 'Fila',
    Users: 'Utilizadores',
    System: 'Sistema',
    'checking…': 'a verificar…',
    online: 'online',
    unreachable: 'inacessível',
    'Read-only': 'Só de leitura',
    Menu: 'Menu',
    Back: 'Voltar',
    'Attention items': 'Itens a precisar de atenção',
    'This account is read-only.': 'Esta conta é só de leitura.',
    'Look round freely: nothing you change here is saved.':
      'Pode explorar-se à vontade: nada do que for alterado aqui fica guardado.',

    // components/ui.tsx
    Conflict: 'Conflito',
    'Something went wrong': 'Algo correu mal',
    Cancel: 'Cancelar',
    'Working…': 'A processar…',
  },
  plurals: {
    '{n} active token': { one: '{n} token ativo', other: '{n} tokens ativos' },
    '{n} other session was signed out. This device stays logged in.': {
      one: 'Foi terminada {n} outra sessão. Este dispositivo mantém a sessão iniciada.',
      other: 'Foram terminadas {n} outras sessões. Este dispositivo mantém a sessão iniciada.',
    },
  },
}
