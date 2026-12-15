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

    // screens/Settings.tsx: time zone
    'Time zone': 'Fuso horário',
    'could not be saved · the server may not know this zone':
      'não foi possível guardar · o servidor pode não conhecer este fuso',
    'where you live · decides which day a session or a workout is on':
      'onde vives · decide em que dia fica uma sessão ou um treino',
    'not set · days are counted in UTC': 'não definido · os dias são contados em UTC',
    'Use {zone}': 'Usar {zone}',
    'Not set (UTC)': 'Não definido (UTC)',

    // lib/activity.ts
    Running: 'Corrida',
    Walking: 'Caminhada',
    Cycling: 'Ciclismo',
    Strength: 'Força',
    Flexibility: 'Flexibilidade',
    'Mixed cardio': 'Cardio misto',
    Rowing: 'Remo',
    Elliptical: 'Elíptica',
    Snowboarding: 'Snowboard',
    Other: 'Outra',
    Workout: 'Treino',
    Unknown: 'Desconhecida',
    pending: 'pendente',
    fetched: 'recebido',
    synced: 'sincronizado',
    completed: 'concluído',
    skipped: 'saltado',
    missed: 'falhado',
    planned: 'planeado',
    active: 'ativo',
    archived: 'arquivado',

    // screens/Overview.tsx
    'Hey {name}': 'Olá, {name}',
    'Hey there': 'Olá',
    'no recent data': 'sem dados recentes',
    today: 'hoje',
    yesterday: 'ontem',
    Sleep: 'Sono',
    'last night': 'noite passada',
    'Resting HR': 'FC em repouso',
    HRV: 'VFC',
    Weight: 'Peso',
    'Next up': 'A seguir',
    'Calendar →': 'Calendário →',
    'Nothing scheduled in the next 4 weeks — ask your coach to queue a session.':
      'Nada agendado para as próximas 4 semanas — pede ao treinador para pôr uma sessão na fila.',
    'Recent workouts': 'Treinos recentes',
    'All →': 'Todos →',
    'No workouts yet. They arrive from the iPhone app once it is connected.':
      'Ainda não há treinos. Chegam da app do iPhone assim que estiver ligada.',
    'Set it up →': 'Configurar →',
    EFFORT: 'ESFORÇO',
    'Active plan': 'Plano ativo',
    'No active plan. Your LLM coach creates one from a conversation.':
      'Sem plano ativo. O treinador de IA cria um a partir de uma conversa.',
    'W{week}/{total}': 'S{week}/{total}',
    'Current phase ·': 'Fase atual ·',
    'Ends {date}': 'Termina a {date}',
    'Open-ended': 'Sem data de fim',
    'Waiting for the iPhone to fetch them': 'À espera de que o iPhone os vá buscar',
    'Needs attention': 'A precisar de atenção',
    'What your coach knows': 'O que o treinador sabe',
    'Inspect exactly what the LLM sees →': 'Ver exatamente o que a IA vê →',

    // components/PlanCelebration.tsx
    'Plan complete!': 'Plano concluído!',
    NOW: 'AGORA',
    'Sessions done': 'Sessões feitas',
    Weeks: 'Semanas',
    'How was this block?': 'Como correu este bloco?',
    '{n} of 5': '{n} de 5',
    "What worked, what didn't? Your coach reads this when shaping the next block.":
      'O que resultou e o que não resultou? O treinador lê isto ao preparar o próximo bloco.',
    'Not now': 'Agora não',
    'Wrapping up…': 'A concluir…',
    'Complete plan': 'Concluir plano',
    'Next up: {name}': 'A seguir: {name}',
    'Starts {date} — already on your plans.': 'Começa a {date} — já está nos teus planos.',
    'No {activity} plan lined up yet': 'Ainda não há um plano de {activity} a seguir',
    'Start a conversation with your coach to shape the next block — your feedback is already saved for them.':
      'Basta iniciar uma conversa com o treinador para preparar o próximo bloco — o teu feedback já ficou guardado para ele.',
    'Start a conversation with your coach to shape the next block.':
      'Basta iniciar uma conversa com o treinador para preparar o próximo bloco.',
    '{name} is complete 🎉': '{name} está concluído 🎉',
    'The plan window has wrapped up.': 'O período do plano chegou ao fim.',
    'Celebrate & wrap up': 'Celebrar e concluir',

    // components/TrainingLoadCard.tsx
    'The last 7 days cannot be compared with a usual week: no workout in the four weeks before them has an effort score.':
      'Os últimos 7 dias não podem ser comparados com uma semana habitual: nenhum treino das quatro semanas anteriores tem pontuação de esforço.',
    'The last 7 days were about {percent}% more load than your usual week.':
      'Os últimos 7 dias tiveram cerca de {percent}% mais carga do que a tua semana habitual.',
    'The last 7 days were about {percent}% less load than your usual week.':
      'Os últimos 7 dias tiveram cerca de {percent}% menos carga do que a tua semana habitual.',
    'The last 7 days were about the same load as your usual week.':
      'Os últimos 7 dias tiveram mais ou menos a mesma carga que a tua semana habitual.',
    'Training load per week for the last {weeks} weeks': 'Carga de treino por semana nas últimas {weeks} semanas',
    'in progress': 'em curso',
    Load: 'Carga',
    Time: 'Tempo',
    'No effort score': 'Sem pontuação de esforço',
    'Days without a workout': 'Dias sem treino',
    'this week': 'esta semana',
    'Training load · per week': 'Carga de treino · por semana',
    'No workouts yet. Once they arrive from the phone, each week’s load shows here.':
      'Ainda não há treinos. Quando chegarem do telemóvel, a carga de cada semana aparece aqui.',
    'No workouts in the last {weeks} weeks.': 'Sem treinos nas últimas {weeks} semanas.',
    '{recent} from {from} to {to} · {usual} in an average week of the {days} days before':
      '{recent} de {from} a {to} · {usual} numa semana média dos {days} dias anteriores',
    'None of the workouts in these weeks has an effort score, so there is no load to draw.':
      'Nenhum dos treinos destas semanas tem pontuação de esforço, por isso não há carga para desenhar.',
    'Load is a workout’s effort (1 to 10) times its minutes, added up per week. It shows how much you did against what you are used to. It is not a risk score and does not predict injury.':
      'A carga é o esforço de um treino (de 1 a 10) multiplicado pelos seus minutos, somada por semana. Mostra quanto fizeste em comparação com o que é habitual para ti. Não é uma pontuação de risco e não prevê lesões.',

    // screens/Workouts.tsx
    'This month': 'Este mês',
    'Run distance': 'Distância de corrida',
    'Avg run pace': 'Ritmo médio de corrida',
    Energy: 'Energia',
    'all activity types': 'todos os tipos de atividade',
    All: 'Todos',
    'Loading workouts…': 'A carregar os treinos…',
    'No workouts yet': 'Ainda não há treinos',
    'Workouts arrive automatically once the iOS app is installed and connected — every HealthKit session (Apple Watch, Strava, Hevy, Garmin, Bend) syncs here.':
      'Os treinos chegam automaticamente assim que a app de iOS estiver instalada e ligada — todas as sessões do HealthKit (Apple Watch, Strava, Hevy, Garmin, Bend) são sincronizadas para aqui.',
    Activity: 'Atividade',
    Date: 'Data',
    Duration: 'Duração',
    Distance: 'Distância',
    Source: 'Origem',
    Effort: 'Esforço',
    'Has an analysis from your coach': 'Tem uma análise do treinador',
    'Loading…': 'A carregar…',
    'Load more': 'Carregar mais',

    // components/BestEfforts.tsx
    '1 km': '1 km',
    '5 km': '5 km',
    '10 km': '10 km',
    'Half marathon': 'Meia maratona',
    Marathon: 'Maratona',
    'New best': 'Nova marca',
    'Best efforts': 'Melhores marcas',
    'No best efforts yet. They are read from the kilometre splits of runs recorded with GPS, and the shortest is 1 km.':
      'Ainda não há melhores marcas. São lidas dos parciais por quilómetro das corridas gravadas com GPS, e a mais curta é de 1 km.',
    'All-time': 'De sempre',
    'Last {n} days': 'Últimos {n} dias',
    'The fastest stretch inside a run, on the clock, measured along its kilometre splits.':
      'O troço mais rápido dentro de uma corrida, em tempo de relógio, medido pelos parciais por quilómetro.',

    // screens/WorkoutDetail.tsx
    'Loading workout…': 'A carregar o treino…',
    'Avg pace': 'Ritmo médio',
    'Avg HR': 'FC média',
    'Z1 · Recovery': 'Z1 · Recuperação',
    'Z2 · Aerobic': 'Z2 · Aeróbico',
    'Z3 · Tempo': 'Z3 · Tempo',
    'Z4 · Threshold': 'Z4 · Limiar',
    'Z5 · Max': 'Z5 · Máximo',
    'Heart rate': 'Frequência cardíaca',
    '{avg} avg · {peak} max': '{avg} méd. · {peak} máx.',
    '{time} in': 'aos {time}',
    Zone: 'Zona',
    'Averaged over ~{n} samples': 'Média de ~{n} amostras',
    'No heart-rate samples recorded for this session.': 'Não há amostras de frequência cardíaca gravadas nesta sessão.',
    'Matched the coach’s estimate.': 'Igual à estimativa do treinador.',
    'ACTUAL /10': 'REAL /10',
    'ESTIMATED /10': 'ESTIMADO /10',
    'LLM estimated': 'Estimado pela IA',
    'on tgt': 'no alvo',
    'Planned session': 'Sessão planeada',
    Planned: 'Planeado',
    Actual: 'Real',
    Skipped: 'Saltado',
    Moved: 'Movido',
    Adjusted: 'Ajustado',
    'Pain or injury': 'Dor ou lesão',
    'Felt ill': 'Indisposição',
    Tired: 'Cansaço',
    'Ran out of time': 'Faltou tempo',
    Weather: 'Meteorologia',
    'Too hard': 'Demasiado difícil',
    'Felt good': 'Boas sensações',
    'Ran with others': 'Corrida acompanhada',
    'Route was longer': 'O percurso era mais longo',
    'Making up for a missed run': 'Compensar uma corrida falhada',
    'Forgot to stop the watch': 'Esquecimento de parar o relógio',
    'Eased off': 'Ritmo aliviado',
    'Ran by feel': 'Corrida por sensações',
    'Terrain or route': 'Terreno ou percurso',
    'Watch trouble': 'Problemas com o relógio',
    "Did it without the watch's steps": 'Feito sem as etapas do relógio',
    'Shorter than planned: {actual} of about {planned}': 'Mais curto do que o planeado: {actual} de cerca de {planned}',
    'Shorter than planned: {actual} of {planned}': 'Mais curto do que o planeado: {actual} de {planned}',
    'Longer than planned: {actual}, planned about {planned}':
      'Mais longo do que o planeado: {actual}, planeado cerca de {planned}',
    'Longer than planned: {actual}, planned {planned}': 'Mais longo do que o planeado: {actual}, planeado {planned}',
    'Most paced steps run slower than their target':
      'A maioria das etapas com ritmo foi feita mais devagar do que o alvo',
    'Run without the planned steps': 'Corrida feita sem as etapas planeadas',
    'scheduled {date} · {time}': 'agendado para {date} · {time}',
    'Part of <plan>{name}</plan> ({status})': 'Parte de <plan>{name}</plan> ({status})',
    'No reason given yet': 'Ainda sem motivo indicado',
    'Coach’s analysis': 'Análise do treinador',
    'Updated {date}': 'Atualizada a {date}',
    'Written {date}': 'Escrita a {date}',
    '1 km splits': 'Parciais de 1 km',
    'avg {pace}': 'média {pace}',
    Cadence: 'Cadência',
    '{avg} avg spm': '{avg} spm em média',
    Route: 'Percurso',
    'GPS · {n} points · OSM tiles': 'GPS · {n} pontos · mapa OSM',
    'Raw metadata JSON': 'Metadados em bruto (JSON)',
    'Delete workout': 'Eliminar treino',
    'Delete this workout?': 'Eliminar este treino?',
    'This permanently removes the workout and all its samples from the server. The copy in Apple Health is not affected.':
      'Isto remove de forma permanente o treino e todas as suas amostras do servidor. A cópia no Apple Health não é afetada.',
    Delete: 'Eliminar',
    'Remove this analysis?': 'Remover esta análise?',
    'This takes your coach’s analysis off this workout, here and in the phone app. The workout itself stays as it is, and your coach can write a new one.':
      'Isto retira a análise do treinador deste treino, aqui e na app do telemóvel. O treino fica como está, e o treinador pode escrever uma nova.',

    // screens/Calendar.tsx
    'runs from the watch queue · strength from plan schedules':
      'corridas da fila do relógio · força dos horários dos planos',
    'Run and strength session on the same day': 'Corrida e sessão de força no mesmo dia',
    Completed: 'Concluído',
    Missed: 'Falhado',
    Upcoming: 'Por fazer',
    Month: 'Mês',
    Week: 'Semana',
    Run: 'Corrida',
    'Loading schedule…': 'A carregar o calendário…',
    'Previous month': 'Mês anterior',
    'Next month': 'Mês seguinte',
    '+{n} more': '+{n}',
    Prev: 'Anterior',
    Next: 'Seguinte',
    'This week': 'Esta semana',
    Rest: 'Descanso',
    'recovery day': 'dia de recuperação',
    'Hevy routine': 'rotina do Hevy',
    strength: 'força',
    'watch queue': 'fila do relógio',

    // screens/Queue.tsx
    'Watch queue': 'Fila do relógio',
    '{n} feedback': '{n} de feedback',
    'Loading queue…': 'A carregar a fila…',
    'Queue is empty': 'A fila está vazia',
    'Your LLM coach queues structured workouts here; the iOS app syncs them to the Apple Watch. Nothing is waiting right now.':
      'O treinador de IA põe aqui na fila treinos estruturados; a app de iOS sincroniza-os com o Apple Watch. Neste momento não há nada à espera.',
    'Warm-up': 'Aquecimento',
    Work: 'Trabalho',
    Cooldown: 'Arrefecimento',
    unscheduled: 'sem data',
    'Delete queue item': 'Eliminar item da fila',
    'Missed-workout feedback': 'Feedback de treinos falhados',
    'No missed workouts': 'Sem treinos falhados',
    'When a scheduled session is missed, the iOS app records why — those show up here for review.':
      'Quando uma sessão agendada é falhada, a app de iOS regista o motivo — esses registos aparecem aqui para revisão.',
    'Too busy': 'Falta de tempo',
    Soreness: 'Dores musculares',
    Motivation: 'Motivação',
    'Rescheduled → {date}': 'Reagendado → {date}',
    Rescheduled: 'Reagendado',
    Reason: 'Motivo',
    Action: 'Ação',
    Acknowledged: 'Visto',
    Acknowledge: 'Marcar como visto',
    'Delete this queue item?': 'Eliminar este item da fila?',
    '“{title}” will be removed from the watch queue. The watch will never receive it.':
      '“{title}” será removido da fila do relógio. O relógio nunca o vai receber.',
    '“{title}” will be removed from the watch queue.': '“{title}” será removido da fila do relógio.',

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
  contexts: {
    // A reason is "o motivo"; an activity, as in `strings`, is "a atividade".
    reason: { Other: 'Outro' },
    // Counted sessions: "sessões saltadas".
    sessions: { Skipped: 'Saltadas' },
  },
  plurals: {
    '{n} active token': { one: '{n} token ativo', other: '{n} tokens ativos' },
    '{n} other session was signed out. This device stays logged in.': {
      one: 'Foi terminada {n} outra sessão. Este dispositivo mantém a sessão iniciada.',
      other: 'Foram terminadas {n} outras sessões. Este dispositivo mantém a sessão iniciada.',
    },
    '{n} workout': { one: '{n} treino', other: '{n} treinos' },
    '{n} watch item pending sync': {
      one: '{n} item do relógio por sincronizar',
      other: '{n} itens do relógio por sincronizar',
    },
    '{n} missed workout needs review': { one: '{n} treino falhado por rever', other: '{n} treinos falhados por rever' },
    '{n} active note': { one: '{n} nota ativa', other: '{n} notas ativas' },
    '{n} item': { one: '{n} item', other: '{n} itens' },
    '{n} pending': { one: '{n} pendente', other: '{n} pendentes' },
    'The {n} session is in the books.': {
      one: 'A {n} sessão está feita.',
      other: 'As {n} sessões estão todas feitas.',
    },
    'Harder than the coach predicted ({n} point) — logged for plan calibration.': {
      one: 'Mais difícil do que o treinador previu ({n} ponto) — registado para calibrar o plano.',
      other: 'Mais difícil do que o treinador previu ({n} pontos) — registado para calibrar o plano.',
    },
    'Easier than the coach predicted ({n} point) — logged for plan calibration.': {
      one: 'Mais fácil do que o treinador previu ({n} ponto) — registado para calibrar o plano.',
      other: 'Mais fácil do que o treinador previu ({n} pontos) — registado para calibrar o plano.',
    },
    '{n} run without GPS splits is not counted.': {
      one: 'Não é contada {n} corrida sem parciais de GPS.',
      other: 'Não são contadas {n} corridas sem parciais de GPS.',
    },
    'Not enough history yet to compare the last 7 days with a usual week: that takes four weeks, and there is {n} day so far.':
      {
        one: 'Ainda não há histórico suficiente para comparar os últimos 7 dias com uma semana habitual: são precisas quatro semanas, e para já há {n} dia.',
        other:
          'Ainda não há histórico suficiente para comparar os últimos 7 dias com uma semana habitual: são precisas quatro semanas, e para já há {n} dias.',
      },
    '{n} workout in these weeks has no effort score and is not in the load ({time}).': {
      one: '{n} treino destas semanas não tem pontuação de esforço e não entra na carga ({time}).',
      other: '{n} treinos destas semanas não têm pontuação de esforço e não entram na carga ({time}).',
    },
    '{total}g total per day on average over {n} logged day · most recent {shown} shown': {
      one: '{total} g no total por dia, em média, em {n} dia registado · mostrados os {shown} mais recentes',
      other: '{total} g no total por dia, em média, em {n} dias registados · mostrados os {shown} mais recentes',
    },
    '{total}g total per day on average · {n} day shown': {
      one: '{total} g no total por dia, em média · {n} dia mostrado',
      other: '{total} g no total por dia, em média · {n} dias mostrados',
    },
    'The bars are the most recent {shown} of {n} logged day in this range; the average is over all of them.': {
      one: 'As barras são os {shown} mais recentes de {n} dia registado neste intervalo; a média é de todos.',
      other: 'As barras são os {shown} mais recentes de {n} dias registados neste intervalo; a média é de todos.',
    },
  },
}
