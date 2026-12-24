import type { Catalog } from '../i18n'

/**
 * Spanish (Spain). English text → Spanish; anything missing shows in
 * English. `npm run i18n` lists what is missing and what is no longer used.
 *
 * Style: "tú", never "usted". Words Spanish speakers use in English stay
 * English: token, admin, feedback (the queue's missed-workout feedback; what
 * you write about a plan is "comentarios", as in the app). Where Spanish has a
 * plain word it is used: panel (dashboard), servidor, entrenamiento (workout).
 * Names stay as they are: Loopback, Apple Health, Hevy, Claude, ChatGPT.
 *
 * The phone app's Spanish is the reference for words both share: carrera (a
 * run), sesión, plan, bloque, entrenador (the coach), parciales, ritmo,
 * calentamiento, vuelta a la calma, and the reasons a run went differently.
 * An LLM is "la IA". A missed workout is "no realizado" as a status and
 * "perdido" in a sentence.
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
    'The server is busy — wait a moment and try again':
      'El servidor está ocupado — espera un momento e inténtalo de nuevo',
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

    // components/StepResults.tsx and lib/workoutSteps.ts
    'Step by step': 'Paso a paso',
    Step: 'Paso',
    Pace: 'Ritmo',
    'In small under each step, its pace or its heart rate is what was planned.':
      'En pequeño, debajo de cada paso, de su ritmo o de su frecuencia cardiaca, está lo previsto.',
    'Pace over a short rep comes from GPS and can be several seconds off, so look at the reps together.':
      'El ritmo de una repetición corta viene del GPS y puede desviarse varios segundos, así que mira las repeticiones en conjunto.',
    'Heart rate trails the effort, so it is only held against its target on steps of 5 minutes or more.':
      'La frecuencia cardiaca va por detrás del esfuerzo, así que solo se compara con su objetivo en pasos de 5 minutos o más.',
    'Rep {n} of {total}': 'Repetición {n} de {total}',
    'Step {n}': 'Paso {n}',
    'Zone {n}': 'Zona {n}',
    'Not run': 'Sin hacer',
    'On target': 'En el objetivo',
    Faster: 'Más rápido',
    Slower: 'Más lento',
    'Heart rate lower': 'FC más baja',
    'Heart rate higher': 'FC más alta',
    'Cut short': 'Acortado',
    'The planned session was changed and this run may have followed the earlier version, so the steps are shown as the watch recorded them.':
      'La sesión prevista se cambió y puede que esta carrera siguiera la versión anterior, así que los pasos se muestran tal como los registró el reloj.',
    'The planned session is no longer there, so the steps are shown as the watch recorded them.':
      'La sesión prevista ya no existe, así que los pasos se muestran tal como los registró el reloj.',
    'These steps do not fit the planned session, so they are shown as the watch recorded them.':
      'Estos pasos no encajan con la sesión prevista, así que se muestran tal como los registró el reloj.',

    // screens/Workouts.tsx (the mark for an analysis only, so far)
    'Has an analysis from your coach': 'Tiene un análisis de tu entrenador',

    // components/AppearanceCard.tsx, in the phone app's words
    Appearance: 'Apariencia',
    'Light and dark': 'Claro y oscuro',
    'kept in this browser · the phone app has its own': 'se guarda en este navegador · la app del móvil tiene la suya',
    Light: 'Claro',
    Dark: 'Oscuro',
    Theme: 'Tema',
    'Wild Rose': 'Rosa silvestre',
    Sea: 'Mar',
    Dusk: 'Ocaso',
    Ink: 'Tinta',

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

    // components/DataExportCard.tsx, and its line on screens/System.tsx
    'Your data': 'Tus datos',
    'Download my data': 'Descargar mis datos',
    'a zip with your workouts, routes, health data, plans and notes, in formats other programs can read':
      'un zip con tus entrenamientos, rutas, datos de salud, planes y notas, en formatos que otros programas pueden leer',
    '{size} received · keep this page open until it is done':
      '{size} recibidos · deja esta página abierta hasta que termine',
    'Done: {size}, with your other downloads.': 'Listo: {size}, junto a tus otras descargas.',
    'The file shows where you live: your GPS routes are in it, next to your health history, and it is not encrypted. Keep it somewhere private.':
      'El archivo muestra dónde vives: contiene tus rutas GPS, junto a tu historial de salud, y no está cifrado. Guárdalo en un lugar privado.',
    'That was a lot of downloads in a short time. Try again in ten minutes.':
      'Han sido muchas descargas en poco tiempo. Inténtalo de nuevo en diez minutos.',
    'The download broke off and nothing was saved. Try again.':
      'La descarga se interrumpió y no se guardó nada. Inténtalo de nuevo.',
    'Data download rate limit tripped': 'Se alcanzó el límite de descargas de datos',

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
    // components/DataCoverageCard.tsx
    'Data received': 'Datos recibidos',
    'Data': 'Datos',
    'Latest': 'Último',
    'Since': 'Desde',
    '{n} of {total}': '{n} de {total}',
    'Respiratory rate': 'Frecuencia respiratoria',
    'Blood oxygen': 'Oxígeno en sangre',
    'Wrist temperature': 'Temperatura de la muñeca',
    'Resting energy': 'Energía en reposo',
    'Not received so far: {list}. That is as it should be for anything you do not track.':
      'No recibido hasta ahora: {list}. Es lo normal con todo lo que no registras.',
    'If something you do track has stopped, look at what the app syncs in its settings, and at what it may read in the Health app on your iPhone.':
      'Si algo que sí registras ha dejado de llegar, mira qué sincroniza la app en sus ajustes y qué puede leer en la app Salud de tu iPhone.',
    'Nothing has arrived yet. Workouts and health data come from the iPhone app once it is connected.':
      'Aún no ha llegado nada. Los entrenamientos y los datos de salud llegan de la app para iPhone cuando está conectada.',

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

    // lib/activity.ts (the names of activity types are under TrainingLoadCard).
    // A status pill sits on a workout or a plan, both masculine.
    Workout: 'Entrenamiento',
    Unknown: 'Desconocido',
    pending: 'pendiente',
    fetched: 'descargado',
    synced: 'sincronizado',
    completed: 'completado',
    skipped: 'omitido',
    missed: 'no realizado',
    planned: 'previsto',
    active: 'activo',
    archived: 'archivado',
    upcoming: 'próximo',
    abandoned: 'abandonado',

    // screens/Overview.tsx
    'Hey {name}': 'Hola, {name}',
    'Hey there': 'Hola',
    'no recent data': 'sin datos recientes',
    today: 'hoy',
    yesterday: 'ayer',
    Sleep: 'Sueño',
    'last night': 'anoche',
    'Resting HR': 'FC en reposo',
    HRV: 'VFC',
    Weight: 'Peso',
    'Next up': 'A continuación',
    'Calendar →': 'Calendario →',
    'Nothing scheduled in the next 4 weeks — ask your coach to queue a session.':
      'Nada previsto en las próximas 4 semanas — pide a tu entrenador que ponga una sesión en cola.',
    'Recent workouts': 'Entrenamientos recientes',
    'All →': 'Todos →',
    'No workouts yet. They arrive from the iPhone app once it is connected.':
      'Aún no hay entrenamientos. Llegan desde la app para iPhone en cuanto está conectada.',
    'Set it up →': 'Configurar →',
    EFFORT: 'ESFUERZO',
    'Active plan': 'Plan activo',
    'No active plan. Your LLM coach creates one from a conversation.':
      'No hay ningún plan activo. Tu entrenador de IA crea uno a partir de una conversación.',
    'W{week}/{total}': 'S{week}/{total}',
    'Current phase ·': 'Fase actual ·',
    'Ends {date}': 'Termina el {date}',
    'Open-ended': 'Sin fecha de fin',
    'Waiting for the iPhone to fetch them': 'Esperando a que el iPhone los descargue',
    'Needs attention': 'Requiere atención',
    'What your coach knows': 'Lo que sabe tu entrenador',
    'Inspect exactly what the LLM sees →': 'Mira exactamente lo que ve la IA →',

    // components/PlanCelebration.tsx
    'Plan complete!': '¡Plan completado!',
    NOW: 'AHORA',
    'Sessions done': 'Sesiones hechas',
    Weeks: 'Semanas',
    'How was this block?': '¿Qué tal este bloque?',
    '{n} of 5': '{n} de 5',
    "What worked, what didn't? Your coach reads this when shaping the next block.":
      '¿Qué funcionó y qué no? Tu entrenador lo lee al dar forma al próximo bloque.',
    'Not now': 'Ahora no',
    'Wrapping up…': 'Cerrando…',
    'Complete plan': 'Completar el plan',
    'Next up: {name}': 'A continuación: {name}',
    'Starts {date} — already on your plans.': 'Empieza el {date} — ya está en tus planes.',
    'No {activity} plan lined up yet': 'Aún no hay un plan de {activity}',
    'Start a conversation with your coach to shape the next block — your feedback is already saved for them.':
      'Empieza una conversación con tu entrenador para dar forma al próximo bloque — ya tiene guardados tus comentarios.',
    'Start a conversation with your coach to shape the next block.':
      'Empieza una conversación con tu entrenador para dar forma al próximo bloque.',
    '{name} is complete 🎉': '{name} ha terminado 🎉',
    'The plan window has wrapped up.': 'El periodo del plan ha terminado.',
    'Celebrate & wrap up': 'Celebrar y cerrar',

    // screens/Calendar.tsx
    Completed: 'Completado',
    Missed: 'No realizado',
    Skipped: 'Omitido',
    Upcoming: 'Próximo',
    'runs from the watch queue · strength from plan schedules': 'carreras de la cola del reloj · fuerza de los planes',
    'Run and strength session on the same day': 'Carrera y sesión de fuerza el mismo día',
    Month: 'Mes',
    Week: 'Semana',
    Run: 'Carrera',
    'Loading schedule…': 'Cargando el calendario…',
    'Previous month': 'Mes anterior',
    'Next month': 'Mes siguiente',
    '+{n} more': '+{n} más',
    Prev: 'Anterior',
    Next: 'Siguiente',
    'This week': 'Esta semana',
    Rest: 'Descanso',
    'recovery day': 'día de recuperación',
    routine: 'rutina',
    strength: 'fuerza',
    'watch queue': 'cola del reloj',

    // components/WorkoutExtras.tsx and lib/workoutExtras.ts
    'At the end': 'Al terminar',
    'After 1 minute': 'Tras 1 minuto',
    'After 2 minutes': 'Tras 2 minutos',
    'Heart rate after the workout': 'Frecuencia cardiaca tras el entrenamiento',
    'Apple Health’s estimate for this workout': 'Estimación de Apple Health para este entrenamiento',
    Shoes: 'Zapatillas',
    '{distance} in total': '{distance} en total',
    'Taken during the workout': 'Tomado durante el entrenamiento',
    '{n} g carbs': '{n} g de carbohidratos',
    '{n} mg caffeine': '{n} mg de cafeína',
    'at {distance}': 'a los {distance}',

    // screens/Queue.tsx
    'Too busy': 'Demasiado ocupado',
    Sick: 'Enfermedad',
    Injured: 'Lesión',
    Tired: 'Cansado',
    Weather: 'Clima',
    Soreness: 'Agujetas',
    Motivation: 'Motivación',
    'Warm-up': 'Calentamiento',
    Work: 'Trabajo',
    Cooldown: 'Vuelta a la calma',
    'Watch queue': 'Cola del reloj',
    '{n} feedback': '{n} feedback', // English, as Spanish speakers say it; it also keeps the queue's subtitle on one line on a phone
    'Loading queue…': 'Cargando la cola…',
    'Queue is empty': 'La cola está vacía',
    'Your LLM coach queues structured workouts here; the iOS app syncs them to the Apple Watch. Nothing is waiting right now.':
      'Tu entrenador de IA pone aquí en cola entrenamientos estructurados; la app de iOS los sincroniza con el Apple Watch. Ahora mismo no hay nada en espera.',
    unscheduled: 'sin fecha',
    'Delete queue item': 'Eliminar de la cola',
    'Missed-workout feedback': 'Feedback de entrenamientos perdidos',
    'No missed workouts': 'No hay entrenamientos perdidos',
    'When a scheduled session is missed, the iOS app records why — those show up here for review.':
      'Cuando no haces una sesión prevista, la app de iOS anota el motivo — aquí aparecen para que los revises.',
    'Rescheduled → {date}': 'Reprogramado → {date}',
    Rescheduled: 'Reprogramado',
    Adjusted: 'Ajustado',
    Reason: 'Motivo',
    Action: 'Acción',
    Acknowledged: 'Visto',
    Acknowledge: 'Marcar como visto',
    'Delete this queue item?': '¿Eliminar este entrenamiento de la cola?',
    '“{title}” will be removed from the watch queue. The watch will never receive it.':
      '«{title}» se quitará de la cola del reloj. El reloj nunca lo recibirá.',
    '“{title}” will be removed from the watch queue.': '«{title}» se quitará de la cola del reloj.',
    Delete: 'Eliminar',

    // screens/WorkoutDetail.tsx
    'Z1 · Recovery': 'Z1 · Recuperación',
    'Z2 · Aerobic': 'Z2 · Aeróbica',
    'Z3 · Tempo': 'Z3 · Tempo',
    'Z4 · Threshold': 'Z4 · Umbral',
    'Z5 · Max': 'Z5 · Máx.',
    'Heart rate': 'Frecuencia cardiaca',
    '{avg} avg · {peak} max': '{avg} media · {peak} máx.',
    '{time} in': 'a los {time}',
    Zone: 'Zona',
    'Averaged over ~{n} samples': 'Media de ~{n} muestras',
    'Matched the watch’s estimate.': 'Coincide con lo que estimó el reloj.',
    Effort: 'Esfuerzo',
    'ACTUAL /10': 'REAL /10',
    'ESTIMATED /10': 'ESTIMADO /10',
    'Watch estimate': 'Estimado por el reloj',
    Duration: 'Duración',
    'on tgt': 'en objetivo',
    'Planned session': 'Sesión planificada',
    Planned: 'Previsto',
    Actual: 'Real',
    Moved: 'Movido',
    'Pain or injury': 'Dolor o lesión',
    'Felt ill': 'Me encontraba mal',
    'Ran out of time': 'Me quedé sin tiempo',
    'Too hard': 'Demasiado duro',
    'Felt good': 'Me sentí bien',
    'Ran with others': 'Corrí con otras personas',
    'Route was longer': 'La ruta fue más larga',
    'Making up for a missed run': 'Recuperando una carrera perdida',
    'Forgot to stop the watch': 'Olvidé parar el reloj',
    'Eased off': 'Bajé el ritmo',
    'Ran by feel': 'Corrí por sensaciones',
    'Terrain or route': 'Terreno o ruta',
    'Watch trouble': 'Problema con el reloj',
    "Did it without the watch's steps": 'Lo hice sin los pasos del reloj',
    'Shorter than planned: {actual} of about {planned}': 'Más corto de lo previsto: {actual} de unos {planned}',
    'Shorter than planned: {actual} of {planned}': 'Más corto de lo previsto: {actual} de {planned}',
    'Longer than planned: {actual}, planned about {planned}': 'Más largo de lo previsto: {actual}, con unos {planned} previstos',
    'Longer than planned: {actual}, planned {planned}': 'Más largo de lo previsto: {actual}, con {planned} previstos',
    'Most paced steps run slower than their target': 'La mayoría de los pasos con ritmo fueron más lentos que su objetivo',
    'Run without the planned steps': 'Carrera sin los pasos previstos',
    'scheduled {date} · {time}': 'previsto el {date} · {time}',
    'Part of <plan>{name}</plan> ({status})': 'Parte de <plan>{name}</plan> ({status})',
    'No reason given yet': 'Aún sin motivo',
    '1 km splits': 'Parciales de 1 km',
    'avg {pace}': 'media {pace}',
    Cadence: 'Cadencia',
    '{avg} avg spm': '{avg} ppm de media',
    'Loading workout…': 'Cargando el entrenamiento…',
    'Avg pace': 'Ritmo medio',
    'Avg HR': 'FC media',
    'Elevation gain': 'Desnivel positivo',
    Energy: 'Energía',
    'No heart-rate samples recorded for this session.': 'No se registró la frecuencia cardiaca en esta sesión.',
    Route: 'Ruta',
    'GPS · {n} points · OSM tiles': 'GPS · {n} puntos · mapa de OSM',
    'Raw metadata JSON': 'Metadatos en bruto (JSON)',
    'Delete workout': 'Eliminar entrenamiento',
    'Delete this workout?': '¿Eliminar este entrenamiento?',
    'This permanently removes the workout and all its samples from the server. The copy in Apple Health is not affected.':
      'Esto elimina para siempre del servidor el entrenamiento y todas sus muestras. La copia en Apple Health no cambia.',

    // screens/Workouts.tsx
    'This month': 'Este mes',
    'Run distance': 'Distancia corrida',
    'Avg run pace': 'Ritmo medio de carrera',
    'all activity types': 'todos los tipos de actividad',
    'No workouts of this type': 'No hay entrenamientos de este tipo',
    All: 'Todos',
    'Loading workouts…': 'Cargando entrenamientos…',
    'No workouts yet': 'Aún no hay entrenamientos',
    'Workouts arrive automatically once the iOS app is installed and connected — every HealthKit session (Apple Watch, Strava, Hevy, Garmin, Bend) syncs here.':
      'Los entrenamientos llegan solos en cuanto la app de iOS está instalada y conectada — cada sesión de HealthKit (Apple Watch, Strava, Hevy, Garmin, Bend) se sincroniza aquí.',
    Activity: 'Actividad',
    Date: 'Fecha',
    Source: 'Origen',
    'Loading…': 'Cargando…',

    // components/ImportWorkoutsModal.tsx, and the names of what it imports
    Added: 'Añadido',
    'Already there': 'Ya estaba',
    'Already there, route and splits added': 'Ya estaba, se añadieron la ruta y los parciales',
    'What kind of workout is this?': '¿Qué tipo de entrenamiento es?',
    'This file is larger than 16 MB. Unpack it and choose the files in it.':
      'Este archivo ocupa más de 16 MB. Descomprímelo y elige los archivos que contiene.',
    'The file could not be sent. Try again.': 'No se pudo enviar el archivo. Inténtalo de nuevo.',
    'Import workouts': 'Importar entrenamientos',
    'From FIT or GPX files, which Garmin, Strava, Wahoo, Coros and most other apps can export. Choose as many as you like. A workout that is here already is not added again.':
      'Desde archivos FIT o GPX, que Garmin, Strava, Wahoo, Coros y la mayoría de las apps pueden exportar. Elige todos los que quieras. Un entrenamiento que ya está aquí no se añade otra vez.',
    'Choose files': 'Elegir archivos',
    'Waiting…': 'En espera…',
    'Reading…': 'Leyendo…',
    'Importing {n} of {total}': 'Importando {n} de {total}',
    Finished: 'Terminado',
    'Some files do not say what kind of workout they are. They are:':
      'Algunos archivos no indican qué tipo de entrenamiento son. Son:',
    Import: 'Importar',
    Stop: 'Parar',
    'Choose more files': 'Elegir más archivos',
    Hiking: 'Senderismo',
    Swimming: 'Natación',
    'Imported file': 'Archivo importado',
    'No iPhone? Import FIT or GPX files with the button above.':
      '¿No tienes iPhone? Importa archivos FIT o GPX con el botón de arriba.',

    // components/GarminCard.tsx
    'Other watches': 'Otros relojes',
    'The last 30 days': 'Los últimos 30 días',
    'The last year': 'El último año',
    Everything: 'Todo',
    'Connect Garmin Connect': 'Conectar Garmin Connect',
    'Open Personal API Token in Garmin Connect': 'Abre Personal API Token en Garmin Connect',
    'Make a key there and copy it. Choose how long it works; after that you need a new one.':
      'Crea ahí una clave y cópiala. Elige cuánto tiempo funciona; después necesitarás otra.',
    'Paste it here.': 'Pégala aquí.',
    'Fetching your data… {added}': 'Obteniendo tus datos… {added}',
    'Health data from Garmin': 'Datos de salud de Garmin',
    'sleep, heart rate, steps, weight and food · leave this off if the iPhone app sends them': 'sueño, frecuencia cardíaca, pasos, peso y comida · déjalo desactivado si los envía la app del iPhone',
    On: 'Activo',
    'Garmin key': 'Clave de Garmin',
    'Workouts to bring in': 'Entrenamientos que traer',
    'Garmin gives this key to you alone, for your own use. This server keeps it to fetch your data from Garmin, and whoever runs the server can read it.':
      'Garmin te da esta clave solo a ti, para tu propio uso. Este servidor la guarda para obtener tus datos de Garmin, y quien administra el servidor puede leerla.',
    'Checking…': 'Comprobando…',
    'Garmin no longer accepts the key. Make a new one to go on.':
      'Garmin ya no acepta la clave. Crea otra para continuar.',
    'Garmin could not be reached. Trying again later.': 'No se pudo contactar con Garmin. Se intentará más tarde.',
    'Fetching workouts… {added}': 'Obteniendo entrenamientos… {added}',
    'Last checked {when} · {added}': 'Última comprobación: {when} · {added}',
    Beta: 'Beta',
    'for a Garmin watch: your workouts come in by themselves':
      'para un reloj Garmin: tus entrenamientos llegan solos',
    'Enter a new key': 'Introducir otra clave',
    'Check now': 'Comprobar ahora',
    Disconnect: 'Desconectar',
    'Disconnect Garmin Connect?': '¿Desconectar Garmin Connect?',
    'The server forgets your key and stops fetching. What is here stays. You can also delete the key in Garmin Connect.':
      'El servidor olvida tu clave y deja de obtener datos. Lo que ya está aquí se queda. También puedes eliminar la clave en Garmin Connect.',

    // components/ChunkBoundary.tsx
    'This part of the dashboard could not be loaded': 'No se pudo cargar esta parte del panel',
    'The server may be out of reach for a moment.': 'Puede que el servidor no esté disponible en este momento.',
    'Reload the page': 'Recargar la página',
    'Load more': 'Cargar más',

    // screens/Plans.tsx
    Current: 'Actuales',
    Archived: 'Archivados',
    'Loading plans…': 'Cargando los planes…',
    'No plans yet': 'Aún no hay planes',
    'Training plans are created by your LLM coach in conversation — goals, guardrails, phases, and a weekly schedule all land here.':
      'Los planes de entrenamiento los crea tu entrenador de IA en una conversación — objetivos, límites, fases y un horario semanal llegan todos aquí.',
    open: 'abierto',

    // screens/PlanDetail.tsx
    'by week {week}': 'para la semana {week}',
    'W{week}': 'S{week}',
    Plan: 'Plan', // the same in Spanish
    'Loading plan…': 'Cargando el plan…',
    Phases: 'Fases',
    'Phase {n}': 'Fase {n}',
    CURRENT: 'ACTUAL',
    Goals: 'Objetivos',
    Race: 'Carrera',
    'A race': 'Carrera A',
    'B race': 'Carrera B',
    Guardrails: 'Límites',
    'Schedule check': 'Revisión del calendario',
    sound: 'correcto',
    'pace-estimated': 'estimado por el ritmo',
    'Upcoming weeks': 'Próximas semanas',
    'wk {date}': 'sem. {date}',
    '<b>{distance}</b> planned (+{done} done)': '<b>{distance}</b> previstos (+{done} hechos)',
    '<b>{distance}</b> planned': '<b>{distance}</b> previstos',
    'long {distance}': 'tirada larga {distance}',
    '{ratio}× base': '{ratio}× la base',
    'no baseline': 'sin base',
    'Deterministic checks vs your last 4 weeks of training · ≈ volumes rest on a pace estimate':
      'Comprobaciones con reglas fijas frente a tus últimas 4 semanas de entrenamiento · los volúmenes con ≈ se basan en una estimación del ritmo',
    'Weekly schedule': 'Horario semanal',
    Sessions: 'Sesiones',
    '{weeks} wk from {date}': '{weeks} sem. desde el {date}',
    'Next sessions': 'Próximas sesiones',
    'Athlete context': 'Contexto del atleta',
    Background: 'Antecedentes',
    'unrecognised key': 'clave no reconocida',
    'Queued sessions from this plan': 'Sesiones de este plan en la cola',

    // lib/activity.ts: note kinds
    Decision: 'Decisión',
    Preference: 'Preferencia',
    Constraint: 'Restricción',
    Context: 'Contexto',
    Observation: 'Observación',
    Blocker: 'Obstáculo',
    Feedback: 'Comentario',
    Decisions: 'Decisiones',
    Preferences: 'Preferencias',
    Constraints: 'Restricciones',
    Contexts: 'Contextos',
    Observations: 'Observaciones',
    Blockers: 'Obstáculos',
    Feedbacks: 'Comentarios',

    // screens/Notes.tsx
    'Edit note': 'Editar nota',
    'Correcting the coach’s memory is a first-class action — the LLM reads this back.':
      'Corregir la memoria de tu entrenador es parte del uso normal — la IA vuelve a leer esto.',
    Kind: 'Tipo',
    'Body (optional)': 'Texto (opcional)',
    Importance: 'Importancia',
    'Expires (optional)': 'Caduca (opcional)',
    Save: 'Guardar',
    'Loading context…': 'Cargando el contexto…',
    'What your coach sees': 'Lo que ve tu entrenador',
    'Resolved active plan': 'Plan activo encontrado',
    'No active plan resolved.': 'No se encontró ningún plan activo.',
    'Ranked notes fed to LLM': 'Notas que recibe la IA, por orden',
    'No notes in the context window.': 'No hay notas en la ventana de contexto.',
    'Expired & low-importance notes are omitted. Edit or delete any note to correct what the coach remembers.':
      'Se omiten las notas caducadas y las de poca importancia. Edita o elimina cualquier nota para corregir lo que recuerda tu entrenador.',
    'Coach notes': 'Notas del entrenador',
    'Loading notes…': 'Cargando las notas…',
    'No notes yet': 'Aún no hay notas',
    'As you talk to your LLM coach it distils decisions, preferences, constraints and observations into notes here — its memory between conversations.':
      'Mientras hablas con tu entrenador de IA, él resume aquí en notas las decisiones, preferencias, restricciones y observaciones — es su memoria entre conversaciones.',
    'life context': 'contexto personal',
    Expired: 'Caducada',
    Edit: 'Editar',
    'Delete this note?': '¿Eliminar esta nota?',
    'The coach will no longer see it in any future conversation.':
      'Tu entrenador dejará de verla en cualquier conversación futura.',

    // screens/Health.tsx
    '{n}d': '{n} d',
    '30d': '30 d',
    '90d': '90 d',
    '1y': '1 año',
    'Recovery · resting HR + HRV': 'Recuperación · FC en reposo + VFC',
    'RHR {n} bpm': 'FC reposo {n} bpm', // the dashboard shows bpm as a unit everywhere; "ppm" here is steps per minute
    'HRV {n} ms': 'VFC {n} ms',
    'Sleep · weekly': 'Sueño · semanal',
    '{value} avg': '{value} de media',
    'Asleep · avg': 'Dormido · media',
    Asleep: 'Dormido',
    Deep: 'Profundo',
    Core: 'Básico',
    REM: 'REM', // the same in Spanish
    'No stage breakdown recorded.': 'No se registraron las fases del sueño.',
    'Stage unknown': 'Fase desconocida',
    'Nothing recorded.': 'No se registró nada.',
    'Body fat': 'Grasa corporal',
    'Lean mass': 'Masa magra',
    'VO2 max': 'VO2 máx.',
    'Steps · weekly average': 'Pasos · media semanal',
    'Daily steps': 'Pasos diarios',
    'Steps · avg/day': 'Pasos · media/día',
    Steps: 'Pasos',
    'Active · avg/day': 'Activa · media/día',
    'Active energy': 'Energía activa',
    'Health trends': 'Tendencias de salud',
    'Loading metrics…': 'Cargando las métricas…',
    'No health data in this range': 'No hay datos de salud en este periodo',
    'Daily metrics (sleep, resting HR, HRV, weight, steps) come from the iOS app, or from Garmin Connect if you switched that on in Settings. Widen the range, or check that the app is logged in.':
      'Las métricas diarias (sueño, FC en reposo, VFC, peso, pasos) llegan desde la app de iOS, o desde Garmin Connect si lo has activado en Ajustes. Amplía el periodo o comprueba que la app tiene la sesión iniciada.',
    'week of {date}': 'semana del {date}',

    // components/SleepTimesChart.tsx
    'Sleep times': 'Horario de sueño',
    'Sleep times · weekly average': 'Horario de sueño · media semanal',
    'Fell asleep': 'Hora de dormirse',
    'Woke up': 'Hora de despertar',
    'Awake': 'Despierto',
    'Awakenings': 'Despertares',
    'Not enough nights yet for your usual times.': 'Aún no hay suficientes noches para tus horas habituales.',
    'Each night is in the time of where you slept, or of your home time zone ({zone}) when that is not known.':
      'Cada noche aparece en la hora del lugar donde dormiste, o en tu zona horaria ({zone}) si no se sabe.',
    'Each night is in the time of where you slept, or of this browser’s time zone ({zone}) when that is not known. Set your own in Settings, under Calendar.':
      'Cada noche aparece en la hora del lugar donde dormiste, o en la zona horaria de este navegador ({zone}) si no se sabe. Elige la tuya en Ajustes, en Calendario.',

    // components/UsualCharts.tsx and lib/usualRange.ts
    'Not enough readings yet for your usual range': 'Aún no hay suficientes mediciones para tu rango habitual',
    'Usual {low}–{high} {unit}': 'Habitual {low}–{high} {unit}',
    'Last 7 days {recent} · usual {low}–{high} {unit}': 'Últimos 7 días {recent} · habitual {low}–{high} {unit}',
    'The shaded band is your own usual range: where most of your days lay in the four weeks before the last seven days. Ordinary days fall outside it too. It is a description, not a health check.':
      'La banda sombreada es tu propio rango habitual: donde estuvo la mayoría de tus días en las cuatro semanas anteriores a los últimos siete días. También hay días normales que quedan fuera. Es una descripción, no un control de salud.',
    'Breathing rate': 'Frecuencia respiratoria',
    'breaths/min': 'resp./min',

    // components/NutritionCards.tsx
    Carbs: 'Carbos',
    Protein: 'Proteínas',
    Fat: 'Grasas',
    'Macros · grams per day': 'Macros · gramos al día',
    partial: 'parcial',
    Total: 'Total', // the same in Spanish
    'Energy in vs out · kcal per day': 'Ingesta vs. gasto · kcal al día',
    'Food logged': 'Comida registrada',
    'Burned · active + resting': 'Gastada · activa + en reposo',
    'Daily energy intake compared with energy burned, in kilocalories':
      'Energía ingerida al día comparada con la energía gastada, en kilocalorías',
    'still logging': 'aún registrándose',
    Burned: 'Gastada',
    '· active': '· activa',
    '· resting': '· en reposo',
    Balance: 'Balance', // "balance" in Spanish too
    "Today's burn is only the hours elapsed so far, so it isn't paired.":
      'El gasto de hoy solo cuenta las horas transcurridas hasta ahora, así que no se compara.',
    'Resting energy never synced for this day, so there is no total to compare against.':
      'La energía en reposo de este día nunca se sincronizó, así que no hay un total con el que comparar.',
    'No energy data for this day.': 'No hay datos de energía para este día.',
    'Self-reported intake under-reports and resting burn is an estimate, and both errors push the gap the same way — read the direction, not the number. Today is left out: its burn is only the hours elapsed so far.':
      'La ingesta que registras a mano suele quedarse corta y el gasto en reposo es una estimación, y los dos errores desplazan la diferencia en el mismo sentido — fíjate en la dirección, no en la cifra. Hoy queda fuera: su gasto solo cuenta las horas transcurridas hasta ahora.',
    "Showing intake only — resting energy hasn't synced for these days, and active energy alone is about a third of the real total, so pairing against it would invent a deficit.":
      'Solo se muestra la ingesta — la energía en reposo de estos días no se ha sincronizado, y la energía activa sola es más o menos un tercio del total real, así que compararlas inventaría un déficit.',
    'Dimmed days were still being logged.': 'Los días atenuados aún se estaban registrando.',
    'Protein per kg · weekly': 'Proteínas por kg · semanal',
    'Average protein intake per kilogram of bodyweight, by week':
      'Ingesta media de proteínas por kilo de peso corporal, por semana',
    '· per day': '· al día',
    '· weight': '· peso',
    '{logged} of {total} days logged — a sample, not a summary':
      '{logged} de {total} días registrados — una muestra, no un resumen',
    '{logged} of {total} days logged': '{logged} de {total} días registrados',
    'Shaded band = {low}–{high} g/kg, the usual range for an athlete in training':
      'Banda sombreada = {low}–{high} g/kg, el rango habitual para un atleta que entrena',
    'Week by week': 'Semana a semana',
    'most recent {shown} of {n} weeks': 'las {shown} más recientes de {n} semanas',
    'intake · burn · body · load': 'ingesta · gasto · cuerpo · carga',
    'Weekly nutrition, energy balance, body weight and training load':
      'Nutrición, balance energético, peso corporal y carga de entrenamiento por semana',
    Logged: 'Registrados',
    In: 'Ingesta',
    Out: 'Gasto',
    'C / P / F': 'C / P / G',
    Training: 'Entrenamiento',
    'No day this week has both active and resting energy': 'Ningún día de esta semana tiene energía activa y en reposo',
    'No day this week has both a complete intake and a complete burn':
      'Ningún día de esta semana tiene la ingesta y el gasto completos',
    'Averages are per logged day; a low "Logged" count means the week is a sample, not a summary. Self-reported intake usually under-reports — read the trend, not the absolute total. "Out" is active + resting energy, which already includes workout burn.':
      'Las medias son por día registrado; un número bajo en "Registrados" significa que la semana es una muestra, no un resumen. La ingesta que registras a mano suele quedarse corta — fíjate en la tendencia, no en el total absoluto. "Gasto" es la energía activa + en reposo, que ya incluye lo gastado en los entrenamientos.',
    Nutrition: 'Nutrición',
    'No nutrition data in this range': 'No hay datos de nutrición en este periodo',
    'Dietary energy and macros sync from HealthKit via the iOS app, written there by whichever food-logging app you use. Nothing has arrived for these dates yet.':
      'La energía de la dieta y los macros se sincronizan desde HealthKit a través de la app de iOS, donde los escribe la app de registro de comidas que uses. Aún no ha llegado nada para estas fechas.',

    // screens/Welcome.tsx
    Welcome: 'Bienvenida',
    'getting set up': 'primeros pasos',
    'Welcome, {name}': 'Te damos la bienvenida, {name}',
    'Your account is ready. Your training gets here through the iPhone app, and an AI coach can plan with you once it is connected. Each step can also be done later, under Settings.':
      'Tu cuenta está lista. Tus entrenamientos llegan aquí a través de la app para iPhone, y un entrenador de IA puede planificar contigo en cuanto esté conectado. Cada paso también se puede hacer más tarde, en Ajustes.',
    '1 · Get the app': '1 · Descargar la app',
    'Loopback for iPhone': 'Loopback para iPhone',
    'sends your workouts and health data here, and puts planned runs on your Apple Watch':
      'envía aquí tus entrenamientos y datos de salud, y pone las carreras previstas en tu Apple Watch',
    'Get the app': 'Descargar la app',
    '2 · Connect your phone': '2 · Conectar tu teléfono',
    '3 · Connect your coach': '3 · Conectar tu entrenador',
    'Go to your dashboard': 'Ir a tu panel',

    // screens/Join.tsx, lib/invite.ts
    'Pick a username.': 'Elige un nombre de usuario.',
    'A username is at most 32 characters.': 'Un nombre de usuario tiene como máximo 32 caracteres.',
    'Use letters, digits, dots, hyphens or underscores, without spaces.':
      'Usa letras, números, puntos, guiones o guiones bajos, sin espacios.',
    'The password needs at least {n} characters': 'La contraseña necesita al menos {n} caracteres',
    'The two passwords do not match': 'Las dos contraseñas no coinciden',
    'That did not work — is the server reachable?': 'No ha funcionado — ¿se puede acceder al servidor?',
    'This invitation cannot be used': 'Esta invitación no se puede usar',
    'The link is incomplete: open it again from the message it came in.':
      'El enlace está incompleto: vuelve a abrirlo desde el mensaje en el que llegó.',
    'This invitation is no longer valid: it was used, withdrawn, or has expired.':
      'Esta invitación ya no es válida: se usó, se retiró o ha caducado.',
    'If you already made your account, it is a click away. Otherwise ask whoever invited you for a new link.':
      'Si ya creaste tu cuenta, estás a un clic. Si no, pide un enlace nuevo a quien te invitó.',
    'If you already made your account, sign in. Otherwise ask whoever invited you for a new link.':
      'Si ya creaste tu cuenta, inicia sesión. Si no, pide un enlace nuevo a quien te invitó.',
    'Open the dashboard': 'Abrir el panel',
    'The invitation could not be checked': 'No se pudo comprobar la invitación',
    'Too many attempts from this address. Wait a minute, then try again.':
      'Demasiados intentos desde esta dirección. Espera un minuto y vuelve a intentarlo.',
    'The server did not answer. Check your connection, then try again.':
      'El servidor no ha respondido. Comprueba tu conexión y vuelve a intentarlo.',
    'Try again': 'Reintentar',
    'Checking your invitation…': 'Comprobando tu invitación…',
    '{name} invited you to Loopback': '{name} te ha invitado a Loopback',
    'Pick a username and a password. They are yours: {name} does not see the password.':
      'Elige un nombre de usuario y una contraseña. Son tuyos: {name} no ve la contraseña.',
    'This browser is signed in as <b>{username}</b>. Making this account signs it in as the new one instead.':
      'Este navegador tiene la sesión iniciada como <b>{username}</b>. Al crear esta cuenta, la sesión pasa a ser la de la cuenta nueva.',
    'Your name': 'Tu nombre',
    'Password (at least {n} characters)': 'Contraseña (al menos {n} caracteres)',
    'Making your account…': 'Creando tu cuenta…',
    'Make my account': 'Crear mi cuenta',
    'This invitation works once, until {date}': 'Esta invitación funciona una vez, hasta el {date}',

    // screens/OAuthConsent.tsx
    'This request is no longer open': 'Esta solicitud ya no está abierta',
    'It has expired or was already answered. Go back to your assistant and connect again.':
      'Ha caducado o ya se respondió. Vuelve a tu asistente y conéctalo de nuevo.',
    'Could not load the request. Is the server reachable?':
      'No se pudo cargar la solicitud. ¿Se puede acceder al servidor?',
    'Sign in as the athlete': 'Iniciar sesión como atleta',
    'You are signed in as <b>{username}</b>, an admin account. Admins manage members and have no training data, so there is nothing here for {name} to read.':
      'Has iniciado sesión como <b>{username}</b>, una cuenta de administrador. Los administradores gestionan a los miembros y no tienen datos de entrenamiento, así que aquí no hay nada que {name} pueda leer.',
    'Sign out and switch account': 'Cerrar sesión y cambiar de cuenta',
    'Connect {name} to your coach?': '¿Conectar {name} con tu entrenador?',
    '<b>{name}</b> is asking to act as your coach, as <b>{user}</b>.':
      '<b>{name}</b> pide actuar como tu entrenador en nombre de <b>{user}</b>.',
    'Read your workouts, plans and notes, and the health data you share with your coach in the app':
      'Leer tus entrenamientos, planes y notas, y los datos de salud que compartes con tu entrenador en la app',
    'Create and change plans, workouts for your watch and notes':
      'Crear y cambiar planes, entrenamientos para tu reloj y notas',
    'It cannot change your password, your tokens or what you share with your coach':
      'No puede cambiar tu contraseña, tus tokens ni lo que compartes con tu entrenador',
    'Loopback does not know <b>{host}</b> (it calls itself “{name}”). Continue only if this is the app you are setting up.':
      'Loopback no conoce <b>{host}</b> (se presenta como «{name}»). Continúa solo si es la app que estás configurando.',
    'Loopback does not know <b>{host}</b>. Continue only if this is the app you are setting up.':
      'Loopback no conoce <b>{host}</b>. Continúa solo si es la app que estás configurando.',
    'Allow this only if you started it yourself a moment ago. You will be sent back to <b>an app on this computer</b>, and can disconnect it at any time under Settings.':
      'Permítelo solo si lo has iniciado tú hace un momento. Después volverás a <b>una app de este ordenador</b>, y puedes desconectarla cuando quieras en Ajustes.',
    'Allow this only if you started it yourself a moment ago. You will be sent back to <b>{host}</b>, and can disconnect it at any time under Settings.':
      'Permítelo solo si lo has iniciado tú hace un momento. Después volverás a <b>{host}</b>, y puedes desconectarlo cuando quieras en Ajustes.',
    'Something went wrong. Try again.': 'Algo ha salido mal. Inténtalo de nuevo.',
    'This app asked to be answered at an address Loopback will not open. Nothing was sent.':
      'Esta app pidió recibir la respuesta en una dirección que Loopback no abre. No se ha enviado nada.',
    'Returning…': 'Volviendo…',
    Allow: 'Permitir',
    '{name} never sees your password': '{name} nunca ve tu contraseña',

    // components/ConnectPhoneModal.tsx, lib/phonePairing.ts
    '{device} is connected': '{device} está conectado',
    'Your phone is connected': 'Tu teléfono está conectado',
    'It is signed in as you and listed under Devices & tokens, where you can remove it again.':
      'Tiene la sesión iniciada con tu cuenta y aparece en Dispositivos y tokens, donde puedes quitarlo.',
    'Connect the phone app': 'Conectar la app del teléfono',
    'Open Loopback on your iPhone, tap <b>Scan QR code</b> on the sign-in screen and point it at this code. It signs the phone in as <b>{name}</b>, with no address or password to type.':
      'Abre Loopback en tu iPhone, toca <b>Escanear código QR</b> en la pantalla de inicio de sesión y apunta a este código. El teléfono inicia sesión como <b>{name}</b>, sin dirección ni contraseña que escribir.',
    'Open in Loopback on this phone': 'Abrir en Loopback en este teléfono',
    'Making a code…': 'Creando un código…',
    'This code has expired.': 'Este código ha caducado.',
    'New code': 'Código nuevo',
    'No code could be made.': 'No se pudo crear un código.',
    'Enter an address below to show the code.': 'Escribe una dirección abajo para mostrar el código.',
    'Works once · expires in {time}': 'Funciona una vez · caduca en {time}',
    'Server address for the phone': 'Dirección del servidor para el teléfono',
    Close: 'Cerrar',
    'Enter the address the phone should connect to.': 'Escribe la dirección a la que debe conectarse el teléfono.',
    'Enter the address their device should connect to.':
      'Escribe la dirección a la que debe conectarse su dispositivo.',
    'Enter the full address, starting with http:// or https://.':
      'Escribe la dirección completa, empezando por http:// o https://.',
    'This address only works on this computer. Enter the one the phone can reach: the server’s name or IP address on your network, with the same port.':
      'Esta dirección solo funciona en este ordenador. Escribe una a la que llegue el teléfono: el nombre o la dirección IP del servidor en tu red, con el mismo puerto.',
    'This address only works on this computer. Enter the one their device can reach: the server’s name or IP address on your network, with the same port.':
      'Esta dirección solo funciona en este ordenador. Escribe una a la que llegue su dispositivo: el nombre o la dirección IP del servidor en tu red, con el mismo puerto.',

    // components/ConnectCoachModal.tsx, lib/coachSetup.ts
    'Preparing…': 'Preparando…',
    Download: 'Descargar',
    'Connect your coach': 'Conectar tu entrenador',
    'Let an AI assistant read your training data and plan with you. Pick the app you use.':
      'Deja que un asistente de IA lea tus datos de entrenamiento y planifique contigo. Elige la app que usas.',
    'To sign in, Claude sends you to <code>{host}</code> on port {port}, which is not the address this dashboard is open at. The device you approve on has to be able to reach it.':
      'Para iniciar sesión, Claude te envía a <code>{host}</code> en el puerto {port}, que no es la dirección en la que está abierto este panel. El dispositivo en el que lo apruebes tiene que poder llegar a ella.',
    'This one can.': 'Este sí puede.',
    'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first: on Tailscale, a rule for that address and port.':
      'Este no ha recibido respuesta hace un momento. Pide antes a quien gestiona el servidor que dé a este dispositivo acceso a esa dirección: en Tailscale, una regla para esa dirección y ese puerto.',
    'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first.':
      'Este no ha recibido respuesta hace un momento. Pide antes a quien gestiona el servidor que dé a este dispositivo acceso a esa dirección.',
    'This contains your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.':
      'Esto contiene tu token. Se muestra <b>solo esta vez</b>; revócalo en Dispositivos y tokens si se filtra. Para configurar otra app, cierra esto y vuelve a conectar: cada app tiene su propio token.',
    'This is your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.':
      'Este es tu token. Se muestra <b>solo esta vez</b>; revócalo en Dispositivos y tokens si se filtra. Para configurar otra app, cierra esto y vuelve a conectar: cada app tiene su propio token.',
    'Nothing to copy but the address: once you approve, the connection appears under Devices & tokens, where you can remove it.':
      'Solo hay que copiar la dirección: cuando lo apruebes, la conexión aparecerá en Dispositivos y tokens, donde puedes quitarla.',
    'Copy address': 'Copiar dirección',
    Copy: 'Copiar',
    'Copy config': 'Copiar configuración',
    'This creates a token named <b>{name}</b> and shows the setup for it. The token works for the coach only: it cannot manage your account or your other tokens. The coach connects to <code>{url}</code>, so the app has to be able to reach this address.':
      'Esto crea un token llamado <b>{name}</b> y muestra su configuración. El token solo sirve para el entrenador: no puede gestionar tu cuenta ni tus otros tokens. El entrenador se conecta a <code>{url}</code>, así que la app tiene que poder llegar a esta dirección.',
    'Create token & show setup': 'Crear token y ver configuración',
    'Select the text to copy': 'Selecciona el texto para copiarlo',
    'Claude (web, phone, desktop)': 'Claude (web, móvil, ordenador)',
    'Download the extension and open the file. Claude Desktop shows it with an Install button.':
      'Descarga la extensión y abre el archivo. Claude Desktop la muestra con un botón Install.',
    'Install it. When it asks for settings, the server address is already filled in: paste the token below into Token.':
      'Instálala. Cuando pida los ajustes, la dirección del servidor ya está rellenada: pega el token de abajo en Token.',
    'Start a new chat and ask “What did I run this week?”':
      'Empieza un chat nuevo y pregunta «¿Qué he corrido esta semana?»',
    'Claude Desktop warns that an extension can access your computer, and lists the developer as unknown. That is expected for an extension installed from a file. This one reads no files: it only passes messages between Claude Desktop and this server.':
      'Claude Desktop avisa de que una extensión puede acceder a tu ordenador y muestra al desarrollador como desconocido. Es lo esperado en una extensión instalada desde un archivo. Esta no lee archivos: solo pasa mensajes entre Claude Desktop y este servidor.',
    'Click “Open in Claude”. Claude shows its “Add custom connector” form with the name and the address below filled in: add it.':
      'Haz clic en «Abrir en Claude». Claude muestra su formulario «Add custom connector» con el nombre y la dirección de abajo ya rellenados: añádelo.',
    'If the form does not open, do it by hand: in Claude, Settings → Connectors → “Add custom connector”, and paste the address below.':
      'Si el formulario no se abre, hazlo a mano: en Claude, Settings → Connectors → «Add custom connector», y pega la dirección de abajo.',
    'Click Connect. Claude sends you to this server to sign in and approve, then back.':
      'Haz clic en Connect. Claude te envía a este servidor para iniciar sesión y aprobarlo, y luego de vuelta.',
    'That is all: the coach is now in Claude on the web, in the phone apps and in Claude Desktop.':
      'Eso es todo: tu entrenador ya está en Claude en la web, en las apps del móvil y en Claude Desktop.',
    'Open in Claude': 'Abrir en Claude',
    'Claude connects from Anthropic’s servers, so this works only when the address below can be reached from the internet. For a server that is only on your home network or tailnet, pick Claude Desktop, which connects through an extension instead.':
      'Claude se conecta desde los servidores de Anthropic, así que esto solo funciona si la dirección de abajo es accesible desde internet. Para un servidor que solo está en tu red doméstica o en tu tailnet, elige Claude Desktop, que se conecta a través de una extensión.',
    'Run this in a terminal.': 'Ejecuta esto en un terminal.',
    'If it says "training" already exists, run "claude mcp remove training --scope user" and try again.':
      'Si dice que "training" ya existe, ejecuta "claude mcp remove training --scope user" y vuelve a intentarlo.',
    'Start Claude Code in any folder and ask “What did I run this week?”':
      'Inicia Claude Code en cualquier carpeta y pregunta «¿Qué he corrido esta semana?»',
    'Open ~/.cursor/mcp.json (create it if it doesn’t exist).': 'Abre ~/.cursor/mcp.json (créalo si no existe).',
    'Paste the block below. If the file already has "mcpServers", add only the "training" entry inside it.':
      'Pega el bloque de abajo. Si el archivo ya tiene "mcpServers", añade solo la entrada "training" dentro.',
    'Restart Cursor.': 'Reinicia Cursor.',
    'Create .vscode/mcp.json in your workspace and paste the block below.':
      'Crea .vscode/mcp.json en tu espacio de trabajo y pega el bloque de abajo.',
    'VS Code asks for the token the first time the server starts. Paste the token shown underneath.':
      'VS Code pide el token la primera vez que se inicia el servidor. Pega el token que aparece debajo.',
    'Add a streamable-HTTP MCP server in your client with this address and header.':
      'Añade en tu cliente un servidor MCP de tipo streamable-HTTP con esta dirección y esta cabecera.',
    'Clients that run in the cloud can’t reach a server that is only on your private network.':
      'Los clientes que se ejecutan en la nube no pueden llegar a un servidor que solo está en tu red privada.',

    // components/InviteModal.tsx, lib/reach.ts
    'Invite someone': 'Invitar a alguien',
    'You get a link to send them. They pick their own username and password, and are then shown how to connect their phone and their coach. You never see their password.':
      'Recibes un enlace para enviárselo. Esa persona elige su propio usuario y contraseña, y después ve cómo conectar su teléfono y su entrenador. Tú nunca ves su contraseña.',
    'Who is it for? (optional)': '¿Para quién es? (opcional)',
    'Greets them by name, and tells your invitations apart while they wait.':
      'Sirve para saludar a esa persona por su nombre y para distinguir tus invitaciones mientras esperan.',
    'Making the link…': 'Creando el enlace…',
    'Make the link': 'Crear el enlace',
    'Invitation for {name}': 'Invitación para {name}',
    'Invitation link': 'Enlace de invitación',
    'Send them this link, or let them scan the code with their phone’s camera. It opens a page where they pick a username and a password.':
      'Envíale este enlace, o deja que escanee el código con la cámara de su teléfono. Abre una página en la que elige un usuario y una contraseña.',
    'This is a Tailscale address. Before the link opens for them, they need:':
      'Es una dirección de Tailscale. Para que el enlace se abra en su dispositivo, esa persona necesita:',
    'This is a private address. Before the link opens for them, they need:':
      'Es una dirección privada. Para que el enlace se abra en su dispositivo, esa persona necesita:',
    'Their part of this, written for them:': 'Su parte, escrita para esa persona:',
    'Could not copy': 'No se pudo copiar',
    'Copy the link with instructions': 'Copiar el enlace con instrucciones',
    'Enter an address below to show the link to send.':
      'Escribe una dirección abajo para mostrar el enlace que enviar.',
    'Works once · good until {date}': 'Funciona una vez · válido hasta el {date}',
    'Copy link': 'Copiar enlace',
    'Loopback invitation': 'Invitación a Loopback',
    'Share…': 'Compartir…',
    'Server address in the link': 'Dirección del servidor en el enlace',
    'The link opens this dashboard, so their device has to be able to reach this address. What that takes is listed above.':
      'El enlace abre este panel, así que su dispositivo tiene que poder llegar a esta dirección. Lo que hace falta para ello aparece arriba.',
    'The link opens this dashboard, so their device has to be able to reach this address. A public address asks nothing more of them. One that only works on your network or VPN needs their device on it.':
      'El enlace abre este panel, así que su dispositivo tiene que poder llegar a esta dirección. Con una dirección pública no tiene que hacer nada más. Con una que solo funciona en tu red o VPN, su dispositivo tiene que estar en ella.',
    'The link is shown <b>only now</b>. If it gets lost, withdraw the invitation under Waiting invitations and make a new one. Making your own athlete account? <a>Open the link in this browser</a>.':
      'El enlace se muestra <b>solo ahora</b>. Si se pierde, retira la invitación en Invitaciones pendientes y crea una nueva. ¿Vas a crear tu propia cuenta de atleta? <a>Abre el enlace en este navegador</a>.',
    'Their device on the server’s network, or on a VPN that leads to it.':
      'Su dispositivo en la red del servidor, o en una VPN que lleve a ella.',
    'At home that is your own network. Over a VPN (WireGuard, ZeroTier and the like) it is that VPN set up on each of their devices and switched on, and let through to {host} on port {port}. Anywhere else the link does not open, and their phone cannot reach the server.':
      'En casa, es tu propia red. Con una VPN (WireGuard, ZeroTier y similares), es esa VPN configurada y activada en cada uno de sus dispositivos, con paso a {host} en el puerto {port}. En cualquier otro sitio el enlace no se abre, y su teléfono no puede llegar al servidor.',
    'Tailscale on every device they will use.': 'Tailscale en todos los dispositivos que vaya a usar.',
    'The phone the app runs on, and whatever opens this link: installed, signed in and switched on.':
      'El teléfono en el que funciona la app, y el dispositivo que abra este enlace: instalado, con la sesión iniciada y activado.',
    'A place on your tailnet.': 'Un sitio en tu tailnet.',
    'Invite them on the Users page of the Tailscale admin console, or share the server’s device with them on the Machines page.':
      'Invita a esa persona en la página Users de la consola de administración de Tailscale, o comparte con ella el dispositivo del servidor en la página Machines.',
    'Access to {host} on port {port}.': 'Acceso a {host} en el puerto {port}.',
    'A tailnet starts out letting every device reach every other. If yours has rules of its own (Access controls in the admin console), add one for them: being on the tailnet is then not enough.':
      'Una tailnet empieza dejando que cada dispositivo llegue a todos los demás. Si la tuya tiene reglas propias (Access controls en la consola de administración), añade una para esa persona: entonces no basta con estar en la tailnet.',
    'The same access to {host} on port {port}.': 'El mismo acceso a {host} en el puerto {port}.',
    'An AI coach sends them to that address to sign in and approve it.':
      'Un entrenador de IA envía a esa persona a esa dirección para iniciar sesión y aprobarlo.',
    'This is a Tailscale address, so the phone needs Tailscale installed, signed in and switched on. If the app still cannot connect, whoever runs the tailnet has to allow the phone to reach {host} on port {port}.':
      'Es una dirección de Tailscale, así que el teléfono necesita Tailscale instalado, con la sesión iniciada y activado. Si aun así la app no puede conectarse, quien gestione la tailnet tiene que permitir que el teléfono llegue a {host} en el puerto {port}.',
    'This is a private address, so the phone connects only while it is on the server’s network, or on a VPN that leads to it.':
      'Es una dirección privada, así que el teléfono solo se conecta mientras esté en la red del servidor, o en una VPN que lleve a ella.',
    'The phone connects to this address, so it has to be able to reach it. A public address works from anywhere. One that only works on your network or VPN needs the phone on it.':
      'El teléfono se conecta a esta dirección, así que tiene que poder llegar a ella. Una dirección pública funciona desde cualquier sitio. Una que solo funciona en tu red o VPN necesita que el teléfono esté en ella.',
    'You are invited to Loopback, a training log on a private server.':
      'Te han invitado a Loopback, un diario de entrenamiento en un servidor privado.',
    'The server is on a Tailscale network, so the link only opens once you are on it:':
      'El servidor está en una red de Tailscale, así que el enlace solo se abre cuando estés en ella:',
    '1. Install Tailscale on your phone, and on your computer if you will use that too.':
      '1. Instala Tailscale en tu teléfono, y en tu ordenador si también lo vas a usar.',
    '2. Sign in to Tailscale with the account that was invited to the network.':
      '2. Inicia sesión en Tailscale con la cuenta que se invitó a la red.',
    '3. Switch Tailscale on.': '3. Activa Tailscale.',
    'The server is on a private network, so the link only opens while your device is on it: the same Wi-Fi as the server, or the VPN you were set up with, switched on.':
      'El servidor está en una red privada, así que el enlace solo se abre mientras tu dispositivo esté en ella: la misma wifi que el servidor, o la VPN que te configuraron, activada.',
    'The link works once, until {date}. Open it and pick a username and a password:':
      'El enlace funciona una vez, hasta el {date}. Ábrelo y elige un usuario y una contraseña:',

    // screens/Users.tsx
    'Create an account by hand': 'Crear una cuenta a mano',
    'You choose the username and the password and pass them on. An invitation lets someone choose their own; this is for another admin, or an account nobody will open a link for.':
      'Tú eliges el usuario y la contraseña y se los pasas. Con una invitación, cada uno elige los suyos; esto es para otro administrador, o para una cuenta para la que nadie va a abrir un enlace.',
    'Display name': 'Nombre para mostrar',
    Role: 'Rol',
    'Password (min {n} characters)': 'Contraseña (mínimo {n} caracteres)',
    'Create account': 'Crear cuenta',
    'Reset password': 'Restablecer contraseña',
    'Set a new password for <b>{name}</b>. Their devices stay logged in — only the password changes.':
      'Define una contraseña nueva para <b>{name}</b>. Sus dispositivos siguen con la sesión iniciada — solo cambia la contraseña.',
    'Set password': 'Definir contraseña',
    'No tokens — no device is logged in for this account.':
      'Sin tokens — ningún dispositivo tiene la sesión iniciada en esta cuenta.',
    'Revoke “{name}” for {user}?': '¿Revocar «{name}» de {user}?',
    'The device using this token stops authenticating immediately. They can log in again on that device to re-add it.':
      'El dispositivo que usa este token deja de autenticarse de inmediato. Puede volver a añadirse iniciando sesión de nuevo en ese dispositivo.',
    'sync {workout} · health {health}': 'sinc. {workout} · salud {health}',
    recovery: 'recuperación',
    body: 'cuerpo',
    activity: 'actividad',
    nutrition: 'nutrición',
    'training only': 'solo entrenamiento',
    'shares {list}': 'comparte {list}',
    'shares {list} · not reported': 'comparte {list} · sin confirmar',
    'Waiting invitations': 'Invitaciones pendientes',
    'For {name}': 'Para {name}',
    Invitation: 'Invitación',
    'made by {name} {when} · not used yet · good until {date}':
      'creada por {name} {when} · aún sin usar · válida hasta el {date}',
    Withdraw: 'Retirar',
    'Withdraw the invitation for {name}?': '¿Retirar la invitación para {name}?',
    'Withdraw this invitation?': '¿Retirar esta invitación?',
    'Its link stops working at once. Whoever still opens it is told the invitation is no longer valid.':
      'Su enlace deja de funcionar de inmediato. A quien aún lo abra se le dirá que la invitación ya no es válida.',
    'The account is removed, and invitation links this admin made that are still waiting stop working.':
      'Se elimina la cuenta, y los enlaces de invitación que creó este administrador y que siguen pendientes dejan de funcionar.',
    'The account is removed with anything stored for it. It holds no workouts.':
      'Se elimina la cuenta con todo lo que tenga guardado. No tiene entrenamientos.',
    'User management': 'Gestión de usuarios',
    'household accounts': 'cuentas del hogar',
    'Household members': 'Miembros del hogar',
    'Create by hand': 'Crear a mano',
    'Loading members…': 'Cargando los miembros…',
    Tokens: 'Tokens', // English, as Spanish speakers say it
    'Last seen': 'Última actividad',
    Status: 'Estado',
    Actions: 'Acciones',
    You: 'Tú',
    "Show this member's tokens": 'Mostrar los tokens de este miembro',
    Active: 'Activo',
    Off: 'Inactivo',
    'This account can be looked at and not changed': 'Esta cuenta puede mirar, pero no cambiar nada',
    Deactivate: 'Desactivar',
    Reactivate: 'Reactivar',
    'Deactivating a member revokes all their tokens — their devices stop authenticating immediately. A deactivated account keeps its data and can be reactivated, or deleted for good. Nobody can register on their own: an account is made here, or by someone you gave an invitation link.':
      'Desactivar a un miembro revoca todos sus tokens — sus dispositivos dejan de autenticarse de inmediato. Una cuenta desactivada conserva sus datos y se puede reactivar, o eliminar para siempre. Nadie puede registrarse por su cuenta: una cuenta se crea aquí, o la crea alguien a quien diste un enlace de invitación.',
    'Delete {name} for good?': '¿Eliminar a {name} para siempre?',
    'This cannot be undone. The username <b>{username}</b> becomes free for a new account. Backups made before now still hold the account until they are replaced by newer ones.':
      'No se puede deshacer. El nombre de usuario <b>{username}</b> queda libre para una cuenta nueva. Las copias de seguridad hechas hasta ahora siguen conteniendo la cuenta hasta que se sustituyan por otras más recientes.',
    'Delete for good': 'Eliminar para siempre',
    'Deactivate {name}?': '¿Desactivar a {name}?',
    'All their tokens are revoked — every device stops authenticating immediately. Their data is kept and the account can be reactivated later, or deleted for good.':
      'Se revocan todos sus tokens — todos los dispositivos dejan de autenticarse de inmediato. Sus datos se conservan y la cuenta se puede reactivar más tarde, o eliminar para siempre.',

    // screens/System.tsx
    unknown: 'desconocido',
    admin: 'admin', // as on the role pill
    '{who} connected a phone with a QR code ({device})': '{who} conectó un teléfono con un código QR ({device})',
    '{who} connected a phone with a QR code': '{who} conectó un teléfono con un código QR',
    '{who} signed in ({device})': '{who} inició sesión ({device})',
    '{who} signed in': '{who} inició sesión',
    'A QR code for the phone app was refused (expired, used or unknown)':
      'Se rechazó un código QR para la app del teléfono (caducado, usado o desconocido)',
    'Failed login for “{who}”': 'Inicio de sesión fallido de «{who}»',
    'Login rate limit tripped': 'Se alcanzó el límite de intentos de inicio de sesión',
    'Phone QR code rate limit tripped': 'Se alcanzó el límite de códigos QR del teléfono',
    'Invitation link rate limit tripped': 'Se alcanzó el límite de enlaces de invitación',
    'Assistant sign-in rate limit tripped': 'Se alcanzó el límite de inicios de sesión de asistentes',
    'Sign-in rate limit tripped': 'Se alcanzó el límite de inicios de sesión',
    '{who} changed their password': '{who} cambió su contraseña',
    "{actor} reset {who}'s password": '{actor} restableció la contraseña de {who}',
    '{who} created token “{name}”': '{who} creó el token «{name}»',
    '{who} created token': '{who} creó un token',
    "{actor} revoked {who}'s token “{name}”": '{actor} revocó el token «{name}» de {who}',
    "{actor} revoked {who}'s token": '{actor} revocó un token de {who}',
    '{who} revoked token “{name}”': '{who} revocó el token «{name}»',
    '{who} revoked token': '{who} revocó un token',
    '{who} joined with an invitation from {actor}': '{who} se unió con una invitación de {actor}',
    '{actor} created account {who} (admin)': '{actor} creó la cuenta {who} (administrador)',
    '{actor} created account {who}': '{actor} creó la cuenta {who}',
    '{actor} made an invitation link for {name}': '{actor} creó un enlace de invitación para {name}',
    '{actor} made an invitation link': '{actor} creó un enlace de invitación',
    '{actor} withdrew an invitation for {name}': '{actor} retiró una invitación para {name}',
    '{actor} withdrew an invitation': '{actor} retiró una invitación',
    'An invitation link was refused (used, withdrawn, expired or unknown)':
      'Se rechazó un enlace de invitación (usado, retirado, caducado o desconocido)',
    '{actor} deactivated {who}': '{actor} desactivó a {who}',
    '{actor} reactivated {who}': '{actor} reactivó a {who}',
    '{actor} deleted account {who} (admin)': '{actor} eliminó la cuenta {who} (administrador)',
    '{actor} deleted account {who}': '{actor} eliminó la cuenta {who}',
    '{actor} made {who} read-only': '{actor} dejó a {who} en solo lectura',
    '{actor} let {who} make changes again': '{actor} volvió a dejar que {who} hiciera cambios',
    'First-run setup — admin account “{who}” created': 'Configuración inicial — cuenta de administrador «{who}» creada',
    "{who}'s coach token “{name}” was refused outside the coach ({what})":
      'Se rechazó fuera del entrenador el token de entrenador «{name}» de {who} ({what})',
    "{who}'s coach token “{name}” was refused outside the coach":
      'Se rechazó fuera del entrenador el token de entrenador «{name}» de {who}',
    "{who}'s coach token was refused outside the coach ({what})":
      'Se rechazó fuera del entrenador un token de entrenador de {who} ({what})',
    "{who}'s coach token was refused outside the coach":
      'Se rechazó fuera del entrenador un token de entrenador de {who}',
    "{who}'s token “{name}” rejected — expired": 'Token «{name}» de {who} rechazado — caducado',
    "{who}'s token rejected — expired": 'Token de {who} rechazado — caducado',
    "{who}'s token “{name}” rejected — account inactive": 'Token «{name}» de {who} rechazado — cuenta inactiva',
    "{who}'s token rejected — account inactive": 'Token de {who} rechazado — cuenta inactiva',
    'Rejected unknown token (…{hint})': 'Token desconocido rechazado (…{hint})',
    'Rejected unknown token': 'Token desconocido rechazado',
    'backups · database · auth activity': 'copias de seguridad · base de datos · accesos',
    'Loading system status…': 'Cargando el estado del sistema…',
    'Database backup': 'Copia de seguridad de la base de datos',
    'none found': 'no hay ninguna',
    "no dumps in the mounted backup directory — see the README's Backups section":
      'no hay dumps en el directorio de copias de seguridad montado — consulta la sección Backups del README',
    'Backing up…': 'Haciendo la copia…',
    'Back up now': 'Hacer copia ahora',
    Database: 'Base de datos',
    'v{version} · migration {migration}': 'v{version} · migración {migration}',
    'Auth activity': 'Actividad de acceso',
    'Loading activity…': 'Cargando la actividad…',
    'No auth events recorded yet.': 'Aún no hay eventos de acceso registrados.',
    'from {ip}': 'desde {ip}',

    // lib/api.ts
    Unauthorized: 'No autorizado',
    'Request failed ({status})': 'La solicitud falló ({status})',

    // components/PlanSummary.tsx, lib/planSummary.ts
    'Extra workouts': 'Entrenamientos adicionales',
    'Distance per week · {unit}': 'Distancia por semana · {unit}',
    'Time per week': 'Tiempo por semana',
    'Week {n}': 'Semana {n}',
    'Longest workout': 'Entrenamiento más largo',
    'Distance in a week': 'Distancia en una semana',
    Progress: 'Progreso',
    'Start is the first week with a workout and end the last full week. VO2 max is the first and last reading, resting heart rate the average of the first and last seven days.':
      'El inicio es la primera semana con un entrenamiento y el final, la última semana completa. El VO2 máx. es la primera y la última lectura, y la FC en reposo, la media de los primeros y los últimos siete días.',
    Injury: 'Lesión',
    Illness: 'Enfermedad',
    'still going on': 'aún en curso',
    'What became of the goals': 'Qué fue de los objetivos',
    'Your wrap-up': 'Tu cierre',
    'How it went': 'Cómo fue',
    'Stopped early: it was planned to run until {date}.': 'Terminó antes: estaba previsto hasta el {date}.',
    'No workouts were recorded in the days of this plan.':
      'No se registró ningún entrenamiento en los días de este plan.',
    Setbacks: 'Contratiempos',
    'Your coach has not written a review of this plan. Ask them to look back on it with you and save one.':
      'Tu entrenador aún no ha escrito un balance de este plan. Pídele que lo repase contigo y guarde uno.',
    'Coach’s review': 'Balance de tu entrenador',
    'Remove this review?': '¿Quitar este balance?',
    'This takes your coach’s review off this plan, here and in the phone app, with what it says about the goals. The plan itself stays as it is, and your coach can write a new one.':
      'Esto quita el balance de tu entrenador de este plan, aquí y en la app del móvil, junto con lo que dice de los objetivos. El plan no cambia, y tu entrenador puede escribir uno nuevo.',
    'Workouts in a week': 'Entrenamientos en una semana',
    'Reached in week {week} · best {best}': 'Logrado en la semana {week} · máximo {best}',
    'Best {best}, in week {week}': 'Máximo {best}, en la semana {week}',

    // the Garmin watch: components/ConnectGarminWatchModal.tsx, lib/garminWatch.ts
    'A Garmin watch only connects to an address that starts with https://. Enter one, or set up HTTPS for this server first.': 'Un reloj Garmin solo se conecta a una dirección que empieza por https://. Escribe una, o configura antes HTTPS en este servidor.',
    'This address only works on your own network or VPN, so the phone has to be on it. Whether Garmin Connect then reaches the server has not been tested; a public address is the safer choice.': 'Esta dirección solo funciona en tu propia red o VPN, así que el teléfono tiene que estar en ella. No se ha probado si Garmin Connect llega entonces al servidor; una dirección pública es la opción más segura.',
    'The watch reaches the server through Garmin Connect on your phone, so the phone has to be able to open this address.': 'El reloj llega al servidor a través de Garmin Connect en tu teléfono, así que el teléfono tiene que poder abrir esta dirección.',
    'Connect a Garmin watch': 'Conectar un reloj Garmin',
    'The Loopback app on the watch shows your planned sessions from yesterday to a week ahead, and you open one there to train with it. It is a beta: it has not been tried on every watch.': 'La app Loopback del reloj muestra tus sesiones planificadas desde ayer hasta dentro de una semana, y abres una allí para entrenar con ella. Es una beta: no se ha probado en todos los relojes.',
    'Install the Loopback app on your watch.': 'Instala la app Loopback en tu reloj.',
    'Open the settings of that app in Garmin Connect on your phone.': 'Abre los ajustes de esa app en Garmin Connect en tu teléfono.',
    'Copy the server address and the watch token into them, and save.': 'Copia en ellos la dirección del servidor y el token del reloj, y guarda.',
    'Server address': 'Dirección del servidor',
    'Watch token': 'Token del reloj',
    'It is shown <b>only this once</b>. Revoke it under Devices & tokens to disconnect the watch.': 'Se muestra <b>solo esta vez</b>. Revócalo en Dispositivos y tokens para desconectar el reloj.',
    'This creates a token for the watch. It can read your planned sessions and nothing else. You type it into Garmin Connect, so Garmin stores it with the settings of the app.': 'Esto crea un token para el reloj. Puede leer tus sesiones planificadas y nada más. Lo escribes en Garmin Connect, así que Garmin lo guarda con los ajustes de la app.',
    Beta: 'Beta',
    'optional · your planned sessions in the Loopback app on the watch': 'opcional · tus sesiones planificadas en la app Loopback del reloj',
    'Garmin watch': 'Reloj Garmin',
    'Can read your planned sessions and nothing else.': 'Puede leer tus sesiones planificadas y nada más.',
    'Watch only': 'Solo reloj',
    "{who}'s watch token “{name}” was refused outside the watch app ({what})": 'Se rechazó fuera de la app del reloj el token de reloj «{name}» de {who} ({what})',
  },
  contexts: {
    // Counted sessions are feminine: "sesiones omitidas".
    sessions: { Skipped: 'Omitidas' },
    // An app is "la app"; a group of plans is "los planes".
    app: { Other: 'Otra' },
    plans: { Upcoming: 'Próximos' },
    // Notes are "las notas"; a migration is "la migración".
    notes: { All: 'Todas' },
    migration: { unknown: 'desconocida' },
    // What became of a plan's goal.
    goal: { Met: 'Logrado', 'Partly met': 'Logrado en parte', Missed: 'No logrado' },
    // Columns of the Progress table: a figure at the start, at its best, at the end.
    progress: { Start: 'Inicio', Best: 'Mejor', End: 'Final' },
  },
  plurals: {
    // components/PlanCelebration.tsx
    'The {n} session is in the books.': { one: '{n} sesión completada.', other: 'Las {n} sesiones, completadas.' },
    // screens/Overview.tsx
    '{n} watch item pending sync': {
      one: '{n} entrenamiento pendiente de sincronizar con el reloj',
      other: '{n} entrenamientos pendientes de sincronizar con el reloj',
    },
    '{n} missed workout needs review': {
      one: '{n} entrenamiento perdido por revisar',
      other: '{n} entrenamientos perdidos por revisar',
    },
    '{n} active note': { one: '{n} nota activa', other: '{n} notas activas' },
    // screens/Queue.tsx
    // "ítems", short: the queue's subtitle has room for about 35 characters on a phone.
    '{n} item': { one: '{n} ítem', other: '{n} ítems' },
    '{n} pending': { one: '{n} pendiente', other: '{n} pendientes' },
    // screens/WorkoutDetail.tsx
    'Harder than the watch estimated ({n} point).': {
      one: 'Más duro de lo que estimó el reloj ({n} punto).',
      other: 'Más duro de lo que estimó el reloj ({n} puntos).',
    },
    'Easier than the watch estimated ({n} point).': {
      one: 'Más fácil de lo que estimó el reloj ({n} punto).',
      other: 'Más fácil de lo que estimó el reloj ({n} puntos).',
    },
    // screens/Workouts.tsx
    '{n} workout': { one: '{n} entrenamiento', other: '{n} entrenamientos' },
    // components/NutritionCards.tsx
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
    // components/GarminCard.tsx
    '{n} workout so far': { one: '{n} entrenamiento hasta ahora', other: '{n} entrenamientos hasta ahora' },
    // screens/Settings.tsx
    '{n} active token': { one: '{n} token activo', other: '{n} tokens activos' },
    // components/NutritionCards.tsx
    'Daily macronutrient grams for the last {n} logged day': {
      one: 'Gramos de macronutrientes de {n} día registrado',
      other: 'Gramos de macronutrientes al día de los últimos {n} días registrados',
    },
    '{balance} kcal/day over {n} paired day': {
      one: '{balance} kcal/día en {n} día comparado',
      other: '{balance} kcal/día en {n} días comparados',
    },
    '{active} active + {resting} resting, over {n} day': {
      one: '{active} activa + {resting} en reposo, en {n} día',
      other: '{active} activa + {resting} en reposo, en {n} días',
    },
    'Averaged over the {n} day with both a complete intake and a complete burn': {
      one: 'Media de {n} día con la ingesta y el gasto completos',
      other: 'Media de los {n} días con la ingesta y el gasto completos',
    },
    // screens/Health.tsx
    '{n} night recorded': { one: '{n} noche registrada', other: '{n} noches registradas' },
    'Stages from {n} night': { one: 'Fases de {n} noche', other: 'Fases de {n} noches' },
    // components/SleepTimesChart.tsx
    'Usually asleep at {asleep} (± {asleepSpread} min) and awake at {awake} (± {awakeSpread} min), over {n} night.':
      {
        one: 'Hora habitual de dormirse: {asleep} (± {asleepSpread} min). Hora habitual de despertar: {awake} (± {awakeSpread} min). En {n} noche.',
        other: 'Hora habitual de dormirse: {asleep} (± {asleepSpread} min). Hora habitual de despertar: {awake} (± {awakeSpread} min). En {n} noches.',
      },
    '{n} day recorded': { one: '{n} día registrado', other: '{n} días registrados' },
    '{n} day of metrics in range': { one: '{n} día con métricas', other: '{n} días con métricas' },
    // screens/Notes.tsx
    '{n} active · what your coach remembers': {
      one: '{n} activa · lo que recuerda tu entrenador',
      other: '{n} activas · lo que recuerda tu entrenador',
    },
    // screens/PlanDetail.tsx
    '{n} finding': { one: '{n} aviso', other: '{n} avisos' },
    // screens/Plans.tsx
    '{n} active': { one: '{n} activo', other: '{n} activos' },
    // screens/PlanDetail.tsx
    '{n} hard': { one: '{n} día duro', other: '{n} días duros' },
    '{n} critical · {total} total': { one: '{n} crítico · {total} en total', other: '{n} críticos · {total} en total' },
    '{n} scheduled': { one: '{n} prevista', other: '{n} previstas' },
    // screens/Notes.tsx
    'Summary · {n} left': { one: 'Resumen · queda {n}', other: 'Resumen · quedan {n}' },
    // screens/Plans.tsx
    '{n} future': { one: '{n} próximo', other: '{n} próximos' },
    '{n} plan': { one: '{n} plan', other: '{n} planes' },
    // screens/System.tsx
    '{actor} deleted account {who} (admin) and its {count} workout': {
      one: '{actor} eliminó la cuenta {who} (administrador) y su {count} entrenamiento',
      other: '{actor} eliminó la cuenta {who} (administrador) y sus {count} entrenamientos',
    },
    '{actor} deleted account {who} and its {count} workout': {
      one: '{actor} eliminó la cuenta {who} y su {count} entrenamiento',
      other: '{actor} eliminó la cuenta {who} y sus {count} entrenamientos',
    },
    '{n} kept': { one: '{n} guardada', other: '{n} guardadas' },
    '{n} health day': { one: '{n} día de salud', other: '{n} días de salud' },
    '{n} user': { one: '{n} usuario', other: '{n} usuarios' },
    // screens/Users.tsx
    'The account is removed with everything stored for it: {count} workout, health data, plans, notes, shoes and settings.':
      {
        one:
          'Se elimina la cuenta con todo lo que tiene guardado: {count} entrenamiento, datos de salud, planes, notas, zapatillas y ajustes.',
        other:
          'Se elimina la cuenta con todo lo que tiene guardado: {count} entrenamientos, datos de salud, planes, notas, zapatillas y ajustes.',
      },
    // components/PlanSummary.tsx, lib/planSummary.ts
    '{n} star out of 5': { one: '{n} estrella de 5', other: '{n} estrellas de 5' },
    '{n} week': { one: '{n} semana', other: '{n} semanas' },
  },
}
