import type { Catalog } from '../i18n'

/**
 * Spanish (Spain). English text → Spanish; anything missing shows in
 * English. `npm run i18n` lists what is missing and what is no longer used.
 *
 * Style: "tú", never "usted". Words Spanish speakers use in English stay
 * English: token, admin. Where Spanish has a plain word it is used: panel
 * (dashboard), servidor, entrenamiento (workout). Names stay as they are:
 * Loopback, Apple Health, Hevy, Claude, ChatGPT.
 */
export const esES: Catalog = {
  strings: {
    // lib/format.ts
    never: 'nunca',
    now: 'ahora',
    '{n}m ago': 'hace {n} min',
    '{n}h ago': 'hace {n} h',
    '{n}d ago': 'hace {n} d',

    // screens/Login.tsx
    'SELF-HOSTED TRAINING': 'ENTRENAMIENTO AUTOALOJADO',
    'Invalid username or password': 'Usuario o contraseña incorrectos',
    'Too many attempts — wait a minute and try again': 'Demasiados intentos — espera un minuto e inténtalo de nuevo',
    'Pick a username': 'Elige un nombre de usuario',
    'Password must be at least 8 characters': 'La contraseña debe tener al menos 8 caracteres',
    'Passwords do not match': 'Las contraseñas no coinciden',
    'Setup is already complete — sign in instead': 'La configuración ya está completa — inicia sesión',
    'Setup failed — is the server reachable?': 'La configuración ha fallado — ¿se puede acceder al servidor?',
    'Create your admin account': 'Crea tu cuenta de administrador',
    'Fresh install — this account manages members and settings. Athletes, yourself included, get their own account from an invitation link you make afterwards.':
      'Instalación nueva — esta cuenta gestiona a los miembros y los ajustes. Los atletas, tú incluido, tienen su propia cuenta a partir de un enlace de invitación que creas después.',
    Username: 'Usuario',
    'Display name (optional)': 'Nombre para mostrar (opcional)',
    Password: 'Contraseña',
    'Confirm password': 'Confirma la contraseña',
    'Creating account…': 'Creando la cuenta…',
    'Create admin account': 'Crear cuenta de administrador',
    'This screen closes for good once the admin account exists':
      'Esta pantalla se cierra para siempre cuando existe la cuenta de administrador',
    'Signing in…': 'Iniciando sesión…',
    'Sign in': 'Iniciar sesión',
    'New here? Ask your household admin for an invitation link':
      '¿Eres nuevo? Pide un enlace de invitación al administrador de tu hogar',

    // screens/WorkoutDetail.tsx (the coach's analysis only, so far)
    'Coach’s analysis': 'Análisis de tu entrenador',
    'Written {date}': 'Escrito el {date}',
    'Updated {date}': 'Actualizado el {date}',
    Remove: 'Quitar',
    'Remove this analysis?': '¿Quitar este análisis?',
    'This takes your coach’s analysis off this workout, here and in the phone app. The workout itself stays as it is, and your coach can write a new one.':
      'Esto quita el análisis de tu entrenador de este entrenamiento, aquí y en la app del móvil. El entrenamiento no cambia, y tu entrenador puede escribir uno nuevo.',

    // screens/Workouts.tsx (the mark for an analysis only, so far)
    'Has an analysis from your coach': 'Tiene un análisis de tu entrenador',

    // screens/Settings.tsx (language and time zone)
    Language: 'Idioma',
    'Dashboard language': 'Idioma del panel',
    'kept in this browser · the phone app follows iOS': 'se guarda en este navegador · la app del móvil sigue a iOS',
    Automatic: 'Automático',
    'Time zone': 'Zona horaria',
    'where you live · decides which day a session or a workout is on':
      'donde vives · decide en qué día cae una sesión o un entrenamiento',
    'not set · days are counted in UTC': 'sin definir · los días se cuentan en UTC',
    'could not be saved · the server may not know this zone':
      'no se pudo guardar · puede que el servidor no conozca esta zona',
    'Use {zone}': 'Usar {zone}',
    'Not set (UTC)': 'Sin definir (UTC)',

    // components/BestEfforts.tsx
    'Best efforts': 'Mejores marcas',
    Distance: 'Distancia',
    'All-time': 'De siempre',
    'Last {n} days': 'Últimos {n} días',
    'New best': 'Nueva marca',
    '1 km': '1 km',
    '5 km': '5 km',
    '10 km': '10 km',
    'Half marathon': 'Media maratón',
    Marathon: 'Maratón',
    'No best efforts yet. They are read from the kilometre splits of runs recorded with GPS, and the shortest is 1 km.':
      'Aún no hay mejores marcas. Se leen de los parciales por kilómetro de las carreras grabadas con GPS, y la más corta es 1 km.',
    'The fastest stretch inside a run, on the clock, measured along its kilometre splits.':
      'El tramo más rápido dentro de una carrera, a reloj, medido sobre sus parciales por kilómetro.',

    // components/TrainingLoadCard.tsx
    'Training load · per week': 'Carga de entrenamiento · por semana',
    'The last 7 days were about {percent}% more load than your usual week.':
      'Los últimos 7 días tuvieron un {percent} % más de carga que tu semana habitual.',
    'The last 7 days were about {percent}% less load than your usual week.':
      'Los últimos 7 días tuvieron un {percent} % menos de carga que tu semana habitual.',
    'The last 7 days were about the same load as your usual week.':
      'Los últimos 7 días tuvieron más o menos la misma carga que tu semana habitual.',
    'The last 7 days cannot be compared with a usual week: no workout in the four weeks before them has an effort score.':
      'Los últimos 7 días no se pueden comparar con una semana habitual: ningún entrenamiento de las cuatro semanas anteriores tiene puntuación de esfuerzo.',
    '{recent} from {from} to {to} · {usual} in an average week of the {days} days before':
      '{recent} del {from} al {to} · {usual} en una semana media de los {days} días anteriores',
    'Training load per week for the last {weeks} weeks': 'Carga de entrenamiento por semana de las últimas {weeks} semanas',
    'in progress': 'en curso',
    'this week': 'esta semana',
    Load: 'Carga',
    Time: 'Tiempo',
    'No effort score': 'Sin puntuación de esfuerzo',
    'Days without a workout': 'Días sin entrenamiento',
    'No workouts yet. Once they arrive from the phone, each week’s load shows here.':
      'Aún no hay entrenamientos. Cuando lleguen desde el móvil, aquí verás la carga de cada semana.',
    'No workouts in the last {weeks} weeks.': 'No hay entrenamientos en las últimas {weeks} semanas.',
    'None of the workouts in these weeks has an effort score, so there is no load to draw.':
      'Ningún entrenamiento de estas semanas tiene puntuación de esfuerzo, así que no hay carga que dibujar.',
    'Load is a workout’s effort (1 to 10) times its minutes, added up per week. It shows how much you did against what you are used to. It is not a risk score and does not predict injury.':
      'La carga es el esfuerzo de un entrenamiento (de 1 a 10) por sus minutos, sumada por semana. Muestra cuánto has hecho frente a lo que estás acostumbrado. No es una puntuación de riesgo y no predice lesiones.',
    Running: 'Correr',
    Walking: 'Caminar',
    Cycling: 'Ciclismo',
    Strength: 'Fuerza',
    Flexibility: 'Flexibilidad',
    'Mixed cardio': 'Cardio mixto',
    Rowing: 'Remo',
    Elliptical: 'Elíptica',
    Snowboarding: 'Snowboard',
    Other: 'Otro',
    // components/ConnectCards.tsx, Layout.tsx, ui.tsx and screens/Settings.tsx
    'Connect the iPhone app': 'Conectar la app para iPhone',
    'scan a QR code with the app instead of typing this server\'s address and your password': 'escanea un código QR con la app en lugar de escribir la dirección de este servidor y tu contraseña',
    'Connect this phone': 'Conectar este teléfono',
    'Show QR code': 'Mostrar código QR',
    'Connect Claude or another assistant': 'Conectar Claude u otro asistente',
    'an extension for Claude Desktop, ready-to-paste setup for Claude Code, Cursor and VS Code': 'una extensión para Claude Desktop y configuración lista para pegar en Claude Code, Cursor y VS Code',
    Connect: 'Conectar',
    Overview: 'Resumen',
    Calendar: 'Calendario',
    Workouts: 'Entrenamientos',
    Plans: 'Planes',
    Notes: 'Notas',
    Health: 'Salud',
    Queue: 'Cola',
    Users: 'Usuarios',
    System: 'Sistema',
    'checking…': 'comprobando…',
    online: 'en línea',
    unreachable: 'sin conexión',
    Settings: 'Ajustes',
    Admin: 'Admin',
    'Read-only': 'Solo lectura',
    Member: 'Miembro',
    'Log out': 'Cerrar sesión',
    Menu: 'Menú',
    Back: 'Atrás',
    'Attention items': 'Avisos',
    'This account is read-only.': 'Esta cuenta es de solo lectura.',
    'Look round freely: nothing you change here is saved.': 'Echa un vistazo con libertad: nada de lo que cambies aquí se guarda.',
    Conflict: 'Conflicto',
    'Something went wrong': 'Algo ha salido mal',
    Cancel: 'Cancelar',
    'Working…': 'Trabajando…',
    'created {date}': 'creado {date}',
    'last used {when}': 'último uso {when}',
    'expired {date}': 'caducó {date}',
    'expires {date}': 'caduca {date}',
    'no expiry': 'sin caducidad',
    'Password changed': 'Contraseña cambiada',
    'No other sessions existed. This device stays logged in.': 'No había otras sesiones. Este dispositivo sigue con la sesión iniciada.',
    Done: 'Hecho',
    'Change password': 'Cambiar contraseña',
    'Changing it signs out every other session; this device stays logged in.': 'Al cambiarla se cierran todas las demás sesiones; este dispositivo sigue con la sesión iniciada.',
    'Current password': 'Contraseña actual',
    'New password (min {n} characters)': 'Contraseña nueva (mínimo {n} caracteres)',
    'Confirm new password': 'Confirmar contraseña nueva',
    'Passwords don\'t match.': 'Las contraseñas no coinciden.',
    'Saving…': 'Guardando…',
    Never: 'Nunca',
    '30 days': '30 días',
    '90 days': '90 días',
    '1 year': '1 año',
    'Token created': 'Token creado',
    'Copy it now — it\'s shown <b>only this once</b> and can\'t be retrieved later. Use it as <code>Authorization: Bearer …</code>': 'Cópialo ahora: se muestra <b>solo esta vez</b> y no se puede recuperar después. Úsalo como <code>Authorization: Bearer …</code>',
    Copied: 'Copiado',
    'Copy token': 'Copiar token',
    'New token': 'Token nuevo',
    'For a script or integration of your own. It can do everything you can, so for an AI assistant use <b>Connect</b> instead: that token works for the coach only.': 'Para un script o una integración propia. Puede hacer todo lo que tú puedes, así que para un asistente de IA usa <b>Conectar</b>: ese token solo sirve para el entrenador.',
    Name: 'Nombre',
    'My script': 'Mi script',
    Expires: 'Caduca',
    'Creating…': 'Creando…',
    'Create token': 'Crear token',
    Metric: 'Métrico',
    Imperial: 'Imperial',
    Monday: 'Lunes',
    Sunday: 'Domingo',
    Profile: 'Perfil',
    Units: 'Unidades',
    'Distance, pace & weight': 'Distancia, ritmo y peso',
    '{units} · also used by the app and your coach': '{units} · también lo usan la app y tu entrenador',
    'miles, min/mi, lb': 'millas, min/mi, lb',
    'kilometers, min/km, kg': 'kilómetros, min/km, kg',
    'Week starts on': 'La semana empieza el',
    'first day of the week on the calendar': 'primer día de la semana en el calendario',
    'Phone app': 'App del teléfono',
    'AI coach': 'Entrenador de IA',
    'Devices & tokens': 'Dispositivos y tokens',
    'Loading tokens…': 'Cargando tokens…',
    'Unnamed token': 'Token sin nombre',
    'This device': 'Este dispositivo',
    'Works for the coach only: it cannot manage your account, your tokens or what you share.': 'Sirve solo para el entrenador: no puede gestionar tu cuenta, tus tokens ni lo que compartes.',
    'Coach only': 'Solo entrenador',
    Revoke: 'Revocar',
    'Log out · revoke this session': 'Cerrar sesión · revocar esta sesión',
    'Revoke “{name}”?': '¿Revocar «{name}»?',
    'this token': 'este token',
    'The device using this token stops authenticating immediately. It can be re-added by logging in again on that device.': 'El dispositivo que usa este token deja de autenticarse de inmediato. Se puede volver a añadir iniciando sesión de nuevo en ese dispositivo.',
    'Log out?': '¿Cerrar sesión?',
    'This revokes the web dashboard\'s token on the server and clears it from this browser.': 'Esto revoca en el servidor el token del panel web y lo borra de este navegador.',
  },
  plurals: {
    // components/NutritionCards.tsx (the counted lines only, so far)
    '{total}g total per day on average over {n} logged day · most recent {shown} shown': {
      one: 'media de {total} g en total al día en {n} día registrado · se muestran los {shown} más recientes',
      other: 'media de {total} g en total al día en {n} días registrados · se muestran los {shown} más recientes',
    },
    '{total}g total per day on average · {n} day shown': {
      one: 'media de {total} g en total al día · {n} día mostrado',
      other: 'media de {total} g en total al día · {n} días mostrados',
    },
    'The bars are the most recent {shown} of {n} logged day in this range; the average is over all of them.': {
      one: 'Las barras son los {shown} más recientes de {n} día registrado en este periodo; la media se calcula sobre todos.',
      other:
        'Las barras son los {shown} más recientes de {n} días registrados en este periodo; la media se calcula sobre todos.',
    },
    // components/BestEfforts.tsx
    '{n} run without GPS splits is not counted.': {
      one: '{n} carrera sin parciales de GPS no se cuenta.',
      other: '{n} carreras sin parciales de GPS no se cuentan.',
    },
    // components/TrainingLoadCard.tsx
    'Not enough history yet to compare the last 7 days with a usual week: that takes four weeks, and there is {n} day so far.':
      {
        one: 'Aún no hay historial suficiente para comparar los últimos 7 días con una semana habitual: hacen falta cuatro semanas, y hasta ahora hay {n} día.',
        other:
          'Aún no hay historial suficiente para comparar los últimos 7 días con una semana habitual: hacen falta cuatro semanas, y hasta ahora hay {n} días.',
      },
    '{n} workout in these weeks has no effort score and is not in the load ({time}).': {
      one: '{n} entrenamiento de estas semanas no tiene puntuación de esfuerzo y no entra en la carga ({time}).',
      other: '{n} entrenamientos de estas semanas no tienen puntuación de esfuerzo y no entran en la carga ({time}).',
    },
    // screens/Settings.tsx
    '{n} other session was signed out. This device stays logged in.': { one: 'Se cerró {n} otra sesión. Este dispositivo sigue con la sesión iniciada.', other: 'Se cerraron {n} otras sesiones. Este dispositivo sigue con la sesión iniciada.' },
    '{n} active token': { one: '{n} token activo', other: '{n} tokens activos' },
  },
}
