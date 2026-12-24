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
    'The server is busy — wait a moment and try again':
      'O servidor está ocupado — é preciso esperar um momento antes de tentar de novo',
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

    // components/AppearanceCard.tsx, in the phone app's words
    Appearance: 'Aspeto',
    'Light and dark': 'Claro e escuro',
    'kept in this browser · the phone app has its own': 'guardado neste browser · a app do telemóvel tem o seu',
    Light: 'Claro',
    Dark: 'Escuro',
    Theme: 'Tema',
    'Wild Rose': 'Rosa-brava',
    Sea: 'Mar',
    Dusk: 'Crepúsculo',
    Ink: 'Tinta',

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

    // components/DataExportCard.tsx, and its line on screens/System.tsx
    'Your data': 'Os teus dados',
    'Download my data': 'Descarregar os meus dados',
    'a zip with your workouts, routes, health data, plans and notes, in formats other programs can read':
      'um zip com os treinos, percursos, dados de saúde, planos e notas, em formatos que outros programas conseguem ler',
    '{size} received · keep this page open until it is done':
      '{size} recebidos · esta página tem de ficar aberta até terminar',
    'Done: {size}, with your other downloads.': 'Concluído: {size}, junto das outras transferências.',
    'The file shows where you live: your GPS routes are in it, next to your health history, and it is not encrypted. Keep it somewhere private.':
      'O ficheiro mostra onde vives: contém os percursos de GPS, ao lado do historial de saúde, e não está cifrado. Deve ser guardado num sítio privado.',
    'That was a lot of downloads in a short time. Try again in ten minutes.':
      'Foram muitas transferências em pouco tempo. Tenta de novo daqui a dez minutos.',
    'The download broke off and nothing was saved. Try again.':
      'A transferência foi interrompida e nada foi guardado. Tenta de novo.',
    'Data download rate limit tripped': 'Limite de transferências de dados atingido',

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
    upcoming: 'por começar',
    abandoned: 'abandonado',

    // components/DataCoverageCard.tsx
    'Data received': 'Dados recebidos',
    'Data': 'Dados',
    'Latest': 'Último',
    'Since': 'Desde',
    '{n} of {total}': '{n} de {total}',
    'Respiratory rate': 'Frequência respiratória',
    'Blood oxygen': 'Oxigénio no sangue',
    'Wrist temperature': 'Temperatura do pulso',
    'Resting energy': 'Energia em repouso',
    'Not received so far: {list}. That is as it should be for anything you do not track.':
      'Ainda não recebido: {list}. É normal para tudo o que não é registado.',
    'If something you do track has stopped, look at what the app syncs in its settings, and at what it may read in the Health app on your iPhone.':
      'Se algo que é registado deixou de chegar, convém ver o que a app sincroniza nas suas definições e o que pode ler na app Saúde do iPhone.',
    'Nothing has arrived yet. Workouts and health data come from the iPhone app once it is connected.':
      'Ainda não chegou nada. Os treinos e os dados de saúde vêm da app do iPhone assim que estiver ligada.',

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

    // components/StepResults.tsx and lib/workoutSteps.ts
    'Step by step': 'Etapa a etapa',
    Step: 'Etapa',
    Pace: 'Ritmo',
    'In small under each step, its pace or its heart rate is what was planned.':
      'Em letra pequena, por baixo de cada etapa, do ritmo ou da frequência cardíaca, está o que foi planeado.',
    'Pace over a short rep comes from GPS and can be several seconds off, so look at the reps together.':
      'O ritmo de uma repetição curta vem do GPS e pode ter um desvio de vários segundos, por isso convém ver as repetições em conjunto.',
    'Heart rate trails the effort, so it is only held against its target on steps of 5 minutes or more.':
      'A frequência cardíaca atrasa-se em relação ao esforço, por isso só é comparada com o objetivo em etapas de 5 minutos ou mais.',
    'Rep {n} of {total}': 'Repetição {n} de {total}',
    'Step {n}': 'Etapa {n}',
    'Zone {n}': 'Zona {n}',
    'Not run': 'Não feita',
    'On target': 'No objetivo',
    Faster: 'Mais rápido',
    Slower: 'Mais lento',
    'Heart rate lower': 'FC mais baixa',
    'Heart rate higher': 'FC mais alta',
    'Cut short': 'Encurtada',
    'The planned session was changed and this run may have followed the earlier version, so the steps are shown as the watch recorded them.':
      'A sessão planeada foi alterada e esta corrida pode ter seguido a versão anterior, por isso as etapas aparecem tal como o relógio as registou.',
    'The planned session is no longer there, so the steps are shown as the watch recorded them.':
      'A sessão planeada já não existe, por isso as etapas aparecem tal como o relógio as registou.',
    'These steps do not fit the planned session, so they are shown as the watch recorded them.':
      'Estas etapas não correspondem à sessão planeada, por isso aparecem tal como o relógio as registou.',

    // screens/Workouts.tsx
    'This month': 'Este mês',
    'Run distance': 'Distância de corrida',
    'Avg run pace': 'Ritmo médio de corrida',
    Energy: 'Energia',
    'all activity types': 'todos os tipos de atividade',
    'No workouts of this type': 'Não há treinos deste tipo',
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

    // components/ImportWorkoutsModal.tsx, and the names of what it imports
    Added: 'Adicionado',
    'Already there': 'Já existia',
    'Already there, route and splits added': 'Já existia, percurso e parciais adicionados',
    'What kind of workout is this?': 'Que tipo de treino é este?',
    'This file is larger than 16 MB. Unpack it and choose the files in it.':
      'Este ficheiro tem mais de 16 MB. Descomprime-o e escolhe os ficheiros que contém.',
    'The file could not be sent. Try again.': 'Não foi possível enviar o ficheiro. Tenta novamente.',
    'Import workouts': 'Importar treinos',
    'From FIT or GPX files, which Garmin, Strava, Wahoo, Coros and most other apps can export. Choose as many as you like. A workout that is here already is not added again.':
      'A partir de ficheiros FIT ou GPX, que o Garmin, o Strava, a Wahoo, a Coros e a maioria das apps conseguem exportar. Escolhe os que quiseres. Um treino que já aqui está não é adicionado outra vez.',
    'Choose files': 'Escolher ficheiros',
    'Waiting…': 'A aguardar…',
    'Reading…': 'A ler…',
    'Importing {n} of {total}': 'A importar {n} de {total}',
    Finished: 'Terminado',
    'Some files do not say what kind of workout they are. They are:':
      'Alguns ficheiros não indicam que tipo de treino são. São:',
    Import: 'Importar',
    Stop: 'Parar',
    'Choose more files': 'Escolher mais ficheiros',
    Hiking: 'Caminhada na natureza',
    Swimming: 'Natação',
    'Imported file': 'Ficheiro importado',
    'No iPhone? Import FIT or GPX files with the button above.':
      'Não tens iPhone? Importa ficheiros FIT ou GPX com o botão acima.',

    // components/GarminCard.tsx
    'Other watches': 'Outros relógios',
    'The last 30 days': 'Os últimos 30 dias',
    'The last year': 'O último ano',
    Everything: 'Tudo',
    'Connect Garmin Connect': 'Ligar o Garmin Connect',
    'Open Personal API Token in Garmin Connect': 'Abre Personal API Token no Garmin Connect',
    'Make a key there and copy it. Choose how long it works; after that you need a new one.':
      'Cria lá uma chave e copia-a. Escolhe durante quanto tempo funciona; depois precisas de outra.',
    'Paste it here.': 'Cola-a aqui.',
    'Fetching your data… {added}': 'A obter os teus dados… {added}',
    'Health data from Garmin': 'Dados de saúde da Garmin',
    'sleep, heart rate, steps, weight and food · leave this off if the iPhone app sends them': 'sono, frequência cardíaca, passos, peso e comida · deixa isto desligado se for a app do iPhone a enviá-los',
    On: 'Ativo',
    'Garmin key': 'Chave da Garmin',
    'Workouts to bring in': 'Treinos a trazer',
    'Garmin gives this key to you alone, for your own use. This server keeps it to fetch your data from Garmin, and whoever runs the server can read it.':
      'A Garmin dá-te esta chave só a ti, para uso próprio. Este servidor guarda-a para ir buscar os teus dados à Garmin, e quem gere o servidor pode lê-la.',
    'Checking…': 'A verificar…',
    'Garmin no longer accepts the key. Make a new one to go on.':
      'A Garmin já não aceita a chave. Cria uma nova para continuar.',
    'Garmin could not be reached. Trying again later.':
      'Não foi possível contactar a Garmin. Nova tentativa mais tarde.',
    'Fetching workouts… {added}': 'A obter treinos… {added}',
    'Last checked {when} · {added}': 'Última verificação: {when} · {added}',
    Beta: 'Beta',
    'for a Garmin watch: your workouts come in by themselves':
      'para um relógio Garmin: os teus treinos chegam sozinhos',
    'Enter a new key': 'Introduzir nova chave',
    'Check now': 'Verificar agora',
    Disconnect: 'Desligar',
    'Disconnect Garmin Connect?': 'Desligar o Garmin Connect?',
    'The server forgets your key and stops fetching. What is here stays. You can also delete the key in Garmin Connect.':
      'O servidor esquece a tua chave e deixa de ir buscar dados. O que já cá está fica. Também podes eliminar a chave no Garmin Connect.',

    // components/ChunkBoundary.tsx
    'This part of the dashboard could not be loaded': 'Não foi possível carregar esta parte do painel',
    'The server may be out of reach for a moment.': 'O servidor pode estar indisponível de momento.',
    'Reload the page': 'Recarregar a página',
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
    'Elevation gain': 'Ganho de elevação',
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
    'Matched the watch’s estimate.': 'Igual à estimativa do relógio.',
    'ACTUAL /10': 'REAL /10',
    'ESTIMATED /10': 'ESTIMADO /10',
    'Watch estimate': 'Estimado pelo relógio',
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
    routine: 'rotina',
    strength: 'força',
    'watch queue': 'fila do relógio',

    // components/WorkoutExtras.tsx and lib/workoutExtras.ts
    'At the end': 'No fim',
    'After 1 minute': 'Após 1 minuto',
    'After 2 minutes': 'Após 2 minutos',
    'Heart rate after the workout': 'Frequência cardíaca após o treino',
    'Apple Health’s estimate for this workout': 'Estimativa do Apple Health para este treino',
    Shoes: 'Sapatilhas',
    '{distance} in total': '{distance} no total',
    'Taken during the workout': 'Consumido durante o treino',
    '{n} g carbs': '{n} g de hidratos',
    '{n} mg caffeine': '{n} mg de cafeína',
    'at {distance}': 'aos {distance}',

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
    Sick: 'Doença',
    Injured: 'Lesão',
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

    // screens/Plans.tsx
    Current: 'Em curso',
    Archived: 'Arquivados',
    'Loading plans…': 'A carregar os planos…',
    'No plans yet': 'Ainda não há planos',
    'Training plans are created by your LLM coach in conversation — goals, guardrails, phases, and a weekly schedule all land here.':
      'Os planos de treino são criados pelo treinador de IA em conversa — objetivos, limites, fases e um horário semanal vêm todos parar aqui.',
    open: 'em aberto',

    // screens/PlanDetail.tsx
    'by week {week}': 'até à semana {week}',
    'W{week}': 'S{week}',
    Plan: 'Plano',
    'Loading plan…': 'A carregar o plano…',
    Phases: 'Fases',
    'Phase {n}': 'Fase {n}',
    CURRENT: 'ATUAL',
    Goals: 'Objetivos',
    Race: 'Prova',
    'A race': 'Prova A',
    'B race': 'Prova B',
    Guardrails: 'Limites',
    'Schedule check': 'Verificação do calendário',
    sound: 'tudo em ordem',
    'pace-estimated': 'estimado pelo ritmo',
    'Upcoming weeks': 'Próximas semanas',
    'wk {date}': 'sem. {date}',
    '<b>{distance}</b> planned (+{done} done)': '<b>{distance}</b> planeados (+{done} feitos)',
    '<b>{distance}</b> planned': '<b>{distance}</b> planeados',
    'long {distance}': 'longo de {distance}',
    '{ratio}× base': '{ratio}× a base',
    'no baseline': 'sem base',
    'Deterministic checks vs your last 4 weeks of training · ≈ volumes rest on a pace estimate':
      'Verificações determinísticas face às tuas últimas 4 semanas de treino · os volumes com ≈ assentam numa estimativa de ritmo',
    'Weekly schedule': 'Horário semanal',
    Sessions: 'Sessões',
    '{weeks} wk from {date}': '{weeks} sem. a partir de {date}',
    'Next sessions': 'Próximas sessões',
    'Athlete context': 'Contexto do atleta',
    Background: 'Histórico',
    'unrecognised key': 'chave não reconhecida',
    'Queued sessions from this plan': 'Sessões deste plano na fila',

    // lib/activity.ts: note kinds
    Decision: 'Decisão',
    Preference: 'Preferência',
    Constraint: 'Restrição',
    Context: 'Contexto',
    Observation: 'Observação',
    Blocker: 'Bloqueio',
    Feedback: 'Feedback',
    Decisions: 'Decisões',
    Preferences: 'Preferências',
    Constraints: 'Restrições',
    Contexts: 'Contextos',
    Observations: 'Observações',
    Blockers: 'Bloqueios',
    Feedbacks: 'Feedback',

    // screens/Notes.tsx
    'Edit note': 'Editar nota',
    'Correcting the coach’s memory is a first-class action — the LLM reads this back.':
      'Corrigir a memória do treinador faz parte do uso normal — a IA volta a ler o que aqui ficar.',
    Kind: 'Tipo',
    'Body (optional)': 'Texto (opcional)',
    Importance: 'Importância',
    'Expires (optional)': 'Validade (opcional)',
    Save: 'Guardar',
    'Loading context…': 'A carregar o contexto…',
    'What your coach sees': 'O que o treinador vê',
    'Resolved active plan': 'Plano ativo encontrado',
    'No active plan resolved.': 'Não foi encontrado nenhum plano ativo.',
    'Ranked notes fed to LLM': 'Notas entregues à IA, por ordem',
    'No notes in the context window.': 'Não há notas na janela de contexto.',
    'Expired & low-importance notes are omitted. Edit or delete any note to correct what the coach remembers.':
      'As notas expiradas e as de pouca importância ficam de fora. Qualquer nota pode ser editada ou eliminada para corrigir o que o treinador recorda.',
    'Coach notes': 'Notas do treinador',
    'Loading notes…': 'A carregar as notas…',
    'No notes yet': 'Ainda não há notas',
    'As you talk to your LLM coach it distils decisions, preferences, constraints and observations into notes here — its memory between conversations.':
      'À medida que falas com o treinador de IA, ele condensa aqui em notas as decisões, preferências, restrições e observações — é a sua memória entre conversas.',
    'life context': 'contexto de vida',
    Expired: 'Expirada',
    Edit: 'Editar',
    'Delete this note?': 'Eliminar esta nota?',
    'The coach will no longer see it in any future conversation.':
      'O treinador deixa de a ver em qualquer conversa futura.',

    // screens/Health.tsx
    '{n}d': '{n} d',
    '30d': '30 d',
    '90d': '90 d',
    '1y': '1 ano',
    'Recovery · resting HR + HRV': 'Recuperação · FC em repouso + VFC',
    'RHR {n} bpm': 'FC rep. {n} bpm',
    'HRV {n} ms': 'VFC {n} ms',
    'Sleep · weekly': 'Sono · semanal',
    '{value} avg': '{value} em média',
    'Asleep · avg': 'A dormir · média',
    Asleep: 'A dormir',
    Deep: 'Profundo',
    Core: 'Essencial',
    REM: 'REM',
    'No stage breakdown recorded.': 'Sem registo das fases do sono.',
    'Stage unknown': 'Fase desconhecida',
    'Nothing recorded.': 'Sem registo.',
    'Body fat': 'Gordura corporal',
    'Lean mass': 'Massa magra',
    'VO2 max': 'VO2 máx.',
    'Steps · weekly average': 'Passos · média semanal',
    'Daily steps': 'Passos diários',
    'Steps · avg/day': 'Passos · média/dia',
    Steps: 'Passos',
    'Active · avg/day': 'Ativa · média/dia',
    'Active energy': 'Energia ativa',
    'Health trends': 'Tendências de saúde',
    'Loading metrics…': 'A carregar as métricas…',
    'No health data in this range': 'Sem dados de saúde neste intervalo',
    'Daily metrics (sleep, resting HR, HRV, weight, steps) come from the iOS app, or from Garmin Connect if you switched that on in Settings. Widen the range, or check that the app is logged in.':
      'As métricas diárias (sono, FC em repouso, VFC, peso, passos) chegam da app de iOS, ou do Garmin Connect se isso estiver ativado nas Definições. Convém alargar o intervalo ou confirmar que a app tem sessão iniciada.',
    'week of {date}': 'semana de {date}',

    // components/SleepTimesChart.tsx
    'Sleep times': 'Horários de sono',
    'Sleep times · weekly average': 'Horários de sono · média semanal',
    'Fell asleep': 'Adormeceu',
    'Woke up': 'Acordou',
    'Awake': 'Acordado',
    'Awakenings': 'Despertares',
    'Not enough nights yet for your usual times.': 'Ainda não há noites suficientes para as tuas horas habituais.',
    'Each night is in the time of where you slept, or of your home time zone ({zone}) when that is not known.':
      'Cada noite aparece na hora do sítio onde dormiste, ou no teu fuso horário ({zone}) quando não se sabe.',
    'Each night is in the time of where you slept, or of this browser’s time zone ({zone}) when that is not known. Set your own in Settings, under Calendar.':
      'Cada noite aparece na hora do sítio onde dormiste, ou no fuso horário deste navegador ({zone}) quando não se sabe. Escolhe o teu em Definições, em Calendário.',

    // components/UsualCharts.tsx and lib/usualRange.ts
    'Not enough readings yet for your usual range': 'Ainda não há medições suficientes para o teu intervalo habitual',
    'Usual {low}–{high} {unit}': 'Habitual {low}–{high} {unit}',
    'Last 7 days {recent} · usual {low}–{high} {unit}': 'Últimos 7 dias {recent} · habitual {low}–{high} {unit}',
    'The shaded band is your own usual range: where most of your days lay in the four weeks before the last seven days. Ordinary days fall outside it too. It is a description, not a health check.':
      'A faixa sombreada é o teu próprio intervalo habitual: onde ficou a maioria dos teus dias nas quatro semanas anteriores aos últimos sete dias. Também há dias normais fora dela. É uma descrição, não um exame de saúde.',
    'Breathing rate': 'Frequência respiratória',
    'breaths/min': 'resp./min',

    // components/NutritionCards.tsx
    Carbs: 'Hidratos',
    Protein: 'Proteína',
    Fat: 'Gordura',
    'Macros · grams per day': 'Macronutrientes · gramas por dia',
    partial: 'parcial',
    Total: 'Total',
    'Energy in vs out · kcal per day': 'Energia ingerida vs. gasta · kcal por dia',
    'Food logged': 'Alimentos registados',
    'Burned · active + resting': 'Gasta · ativa + em repouso',
    'Daily energy intake compared with energy burned, in kilocalories':
      'Energia ingerida por dia comparada com a energia gasta, em quilocalorias',
    'still logging': 'registo ainda em curso',
    Burned: 'Gasta',
    '· active': '· ativa',
    '· resting': '· em repouso',
    Balance: 'Balanço',
    "Today's burn is only the hours elapsed so far, so it isn't paired.":
      'O gasto de hoje só conta as horas já decorridas, por isso não entra na comparação.',
    'Resting energy never synced for this day, so there is no total to compare against.':
      'A energia em repouso deste dia nunca foi sincronizada, por isso não há um total com que comparar.',
    'No energy data for this day.': 'Sem dados de energia para este dia.',
    'Self-reported intake under-reports and resting burn is an estimate, and both errors push the gap the same way — read the direction, not the number. Today is left out: its burn is only the hours elapsed so far.':
      'O que se regista de alimentação fica aquém do real e o gasto em repouso é uma estimativa, e os dois erros puxam a diferença para o mesmo lado — o que conta é o sentido, não o número. O dia de hoje fica de fora: o seu gasto só conta as horas já decorridas.',
    "Showing intake only — resting energy hasn't synced for these days, and active energy alone is about a third of the real total, so pairing against it would invent a deficit.":
      'Só é mostrada a ingestão — a energia em repouso destes dias não foi sincronizada, e a energia ativa sozinha é cerca de um terço do total real, por isso compará-las inventaria um défice.',
    'Dimmed days were still being logged.': 'Os dias esbatidos ainda estavam a ser registados.',
    'Protein per kg · weekly': 'Proteína por kg · semanal',
    'Average protein intake per kilogram of bodyweight, by week':
      'Ingestão média de proteína por quilograma de peso corporal, por semana',
    '· per day': '· por dia',
    '· weight': '· peso',
    '{logged} of {total} days logged — a sample, not a summary':
      '{logged} de {total} dias registados — uma amostra, não um resumo',
    '{logged} of {total} days logged': '{logged} de {total} dias registados',
    'Shaded band = {low}–{high} g/kg, the usual range for an athlete in training':
      'Faixa sombreada = {low}–{high} g/kg, o intervalo habitual para um atleta em treino',
    'Week by week': 'Semana a semana',
    'most recent {shown} of {n} weeks': 'as {shown} mais recentes de {n} semanas',
    'intake · burn · body · load': 'ingestão · gasto · corpo · carga',
    'Weekly nutrition, energy balance, body weight and training load':
      'Nutrição, balanço energético, peso corporal e carga de treino por semana',
    Logged: 'Registados',
    In: 'Ingerida',
    Out: 'Gasta',
    'C / P / F': 'H / P / G',
    Training: 'Treino',
    'No day this week has both active and resting energy': 'Nenhum dia desta semana tem energia ativa e em repouso',
    'No day this week has both a complete intake and a complete burn':
      'Nenhum dia desta semana tem a ingestão e o gasto completos',
    'Averages are per logged day; a low "Logged" count means the week is a sample, not a summary. Self-reported intake usually under-reports — read the trend, not the absolute total. "Out" is active + resting energy, which already includes workout burn.':
      'As médias são por dia registado; poucos dias em "Registados" significam que a semana é uma amostra, não um resumo. O que se regista de alimentação costuma ficar aquém do real — o que conta é a tendência, não o total absoluto. "Gasta" é a energia ativa + em repouso, que já inclui o gasto dos treinos.',
    Nutrition: 'Nutrição',
    'No nutrition data in this range': 'Sem dados de nutrição neste intervalo',
    'Dietary energy and macros sync from HealthKit via the iOS app, written there by whichever food-logging app you use. Nothing has arrived for these dates yet.':
      'A energia ingerida e os macronutrientes são sincronizados do HealthKit através da app de iOS, onde são escritos pela app de registo alimentar que usares. Ainda não chegou nada para estas datas.',

    // screens/Welcome.tsx
    Welcome: 'Boas-vindas',
    'getting set up': 'primeiros passos',
    'Welcome, {name}': 'Olá, {name}',
    'Your account is ready. Your training gets here through the iPhone app, and an AI coach can plan with you once it is connected. Each step can also be done later, under Settings.':
      'A tua conta está pronta. Os treinos chegam aqui através da app do iPhone, e um treinador de IA pode planear contigo assim que estiver ligado. Cada passo também pode ser feito mais tarde, nas Definições.',
    '1 · Get the app': '1 · Obter a app',
    'Loopback for iPhone': 'Loopback para iPhone',
    'sends your workouts and health data here, and puts planned runs on your Apple Watch':
      'envia para aqui os treinos e os dados de saúde, e põe as corridas planeadas no Apple Watch',
    'Get the app': 'Obter a app',
    '2 · Connect your phone': '2 · Ligar o telemóvel',
    '3 · Connect your coach': '3 · Ligar o treinador',
    'Go to your dashboard': 'Ir para o dashboard',

    // screens/Join.tsx, lib/invite.ts
    'Pick a username.': 'Falta escolher um nome de utilizador.',
    'A username is at most 32 characters.': 'Um nome de utilizador tem no máximo 32 caracteres.',
    'Use letters, digits, dots, hyphens or underscores, without spaces.':
      'Só letras, algarismos, pontos, hífenes ou sublinhados, sem espaços.',
    'The password needs at least {n} characters': 'A palavra-passe precisa de pelo menos {n} caracteres',
    'The two passwords do not match': 'As duas palavras-passe não coincidem',
    'That did not work — is the server reachable?': 'Não resultou — o servidor está acessível?',
    'This invitation cannot be used': 'Este convite não pode ser usado',
    'The link is incomplete: open it again from the message it came in.':
      'O link está incompleto: é preciso abri-lo de novo a partir da mensagem em que veio.',
    'This invitation is no longer valid: it was used, withdrawn, or has expired.':
      'Este convite já não é válido: foi usado, retirado ou expirou.',
    'If you already made your account, it is a click away. Otherwise ask whoever invited you for a new link.':
      'Se já criaste a tua conta, está à distância de um clique. Caso contrário, pede um novo link a quem te convidou.',
    'If you already made your account, sign in. Otherwise ask whoever invited you for a new link.':
      'Se já criaste a tua conta, basta iniciar sessão. Caso contrário, pede um novo link a quem te convidou.',
    'Open the dashboard': 'Abrir o dashboard',
    'The invitation could not be checked': 'Não foi possível verificar o convite',
    'Too many attempts from this address. Wait a minute, then try again.':
      'Demasiadas tentativas a partir deste endereço. É preciso esperar um minuto e tentar de novo.',
    'The server did not answer. Check your connection, then try again.':
      'O servidor não respondeu. Convém verificar a ligação e tentar de novo.',
    'Try again': 'Tentar de novo',
    'Checking your invitation…': 'A verificar o convite…',
    '{name} invited you to Loopback': '{name} convidou-te para o Loopback',
    'Pick a username and a password. They are yours: {name} does not see the password.':
      'Escolhe um nome de utilizador e uma palavra-passe. São teus: {name} não vê a palavra-passe.',
    'This browser is signed in as <b>{username}</b>. Making this account signs it in as the new one instead.':
      'Este browser tem sessão iniciada como <b>{username}</b>. Ao criar esta conta, passa a ter sessão iniciada com a nova.',
    'Your name': 'O teu nome',
    'Password (at least {n} characters)': 'Palavra-passe (pelo menos {n} caracteres)',
    'Making your account…': 'A criar a conta…',
    'Make my account': 'Criar a minha conta',
    'This invitation works once, until {date}': 'Este convite funciona uma vez, até {date}',

    // screens/OAuthConsent.tsx
    'This request is no longer open': 'Este pedido já não está aberto',
    'It has expired or was already answered. Go back to your assistant and connect again.':
      'Expirou ou já foi respondido. É preciso voltar ao assistente e ligar de novo.',
    'Could not load the request. Is the server reachable?':
      'Não foi possível carregar o pedido. O servidor está acessível?',
    'Sign in as the athlete': 'Iniciar sessão como atleta',
    'You are signed in as <b>{username}</b>, an admin account. Admins manage members and have no training data, so there is nothing here for {name} to read.':
      'A sessão está iniciada como <b>{username}</b>, uma conta de administrador. Os administradores gerem os membros e não têm dados de treino, por isso não há aqui nada para {name} ler.',
    'Sign out and switch account': 'Terminar sessão e mudar de conta',
    'Connect {name} to your coach?': 'Ligar {name} ao teu treinador?',
    '<b>{name}</b> is asking to act as your coach, as <b>{user}</b>.':
      '<b>{name}</b> está a pedir para atuar como teu treinador, em nome de <b>{user}</b>.',
    'Read your workouts, plans and notes, and the health data you share with your coach in the app':
      'Ler os teus treinos, planos e notas, e os dados de saúde que partilhas com o treinador na app',
    'Create and change plans, workouts for your watch and notes':
      'Criar e alterar planos, treinos para o relógio e notas',
    'It cannot change your password, your tokens or what you share with your coach':
      'Não pode alterar a tua palavra-passe, os teus tokens nem o que partilhas com o treinador',
    'Loopback does not know <b>{host}</b> (it calls itself “{name}”). Continue only if this is the app you are setting up.':
      'O Loopback não conhece <b>{host}</b> (apresenta-se como “{name}”). Continua só se esta for a app que estás a configurar.',
    'Loopback does not know <b>{host}</b>. Continue only if this is the app you are setting up.':
      'O Loopback não conhece <b>{host}</b>. Continua só se esta for a app que estás a configurar.',
    'Allow this only if you started it yourself a moment ago. You will be sent back to <b>an app on this computer</b>, and can disconnect it at any time under Settings.':
      'Permite isto só se tiveres sido tu a iniciá-lo há instantes. Voltas depois para <b>uma app neste computador</b>, e podes desfazer a ligação em qualquer altura nas Definições.',
    'Allow this only if you started it yourself a moment ago. You will be sent back to <b>{host}</b>, and can disconnect it at any time under Settings.':
      'Permite isto só se tiveres sido tu a iniciá-lo há instantes. Voltas depois para <b>{host}</b>, e podes desfazer a ligação em qualquer altura nas Definições.',
    'Something went wrong. Try again.': 'Algo correu mal. Tenta de novo.',
    'This app asked to be answered at an address Loopback will not open. Nothing was sent.':
      'Esta app pediu resposta num endereço que o Loopback não abre. Não foi enviado nada.',
    'Returning…': 'A regressar…',
    Allow: 'Permitir',
    '{name} never sees your password': '{name} nunca vê a tua palavra-passe',

    // components/ConnectPhoneModal.tsx, lib/phonePairing.ts
    '{device} is connected': '{device} está ligado',
    'Your phone is connected': 'O telemóvel está ligado',
    'It is signed in as you and listed under Devices & tokens, where you can remove it again.':
      'Tem sessão iniciada com a tua conta e aparece em Dispositivos e tokens, onde pode ser removido.',
    'Connect the phone app': 'Ligar a app do telemóvel',
    'Open Loopback on your iPhone, tap <b>Scan QR code</b> on the sign-in screen and point it at this code. It signs the phone in as <b>{name}</b>, with no address or password to type.':
      'Abre o Loopback no iPhone, toca em <b>Ler código QR</b> no ecrã de início de sessão e aponta para este código. O telemóvel inicia sessão como <b>{name}</b>, sem endereço nem palavra-passe para escrever.',
    'Open in Loopback on this phone': 'Abrir no Loopback neste telemóvel',
    'Making a code…': 'A criar um código…',
    'This code has expired.': 'Este código expirou.',
    'New code': 'Novo código',
    'No code could be made.': 'Não foi possível criar um código.',
    'Enter an address below to show the code.': 'Falta indicar um endereço abaixo para mostrar o código.',
    'Works once · expires in {time}': 'Funciona uma vez · expira em {time}',
    'Server address for the phone': 'Endereço do servidor para o telemóvel',
    Close: 'Fechar',
    'Enter the address the phone should connect to.': 'Falta indicar o endereço a que o telemóvel se deve ligar.',
    'Enter the address their device should connect to.':
      'Falta indicar o endereço a que o dispositivo da pessoa se deve ligar.',
    'Enter the full address, starting with http:// or https://.':
      'O endereço tem de estar completo, a começar por http:// ou https://.',
    'This address only works on this computer. Enter the one the phone can reach: the server’s name or IP address on your network, with the same port.':
      'Este endereço só funciona neste computador. É preciso indicar um a que o telemóvel consiga chegar: o nome ou o endereço IP do servidor na tua rede, com a mesma porta.',
    'This address only works on this computer. Enter the one their device can reach: the server’s name or IP address on your network, with the same port.':
      'Este endereço só funciona neste computador. É preciso indicar um a que o dispositivo da pessoa consiga chegar: o nome ou o endereço IP do servidor na tua rede, com a mesma porta.',

    // components/ConnectCoachModal.tsx, lib/coachSetup.ts
    'Preparing…': 'A preparar…',
    Download: 'Descarregar',
    'Connect your coach': 'Ligar o treinador',
    'Let an AI assistant read your training data and plan with you. Pick the app you use.':
      'Um assistente de IA passa a poder ler os teus dados de treino e planear contigo. Escolhe a app que usas.',
    'To sign in, Claude sends you to <code>{host}</code> on port {port}, which is not the address this dashboard is open at. The device you approve on has to be able to reach it.':
      'Para iniciar sessão, o Claude envia-te para <code>{host}</code> na porta {port}, que não é o endereço em que este dashboard está aberto. O dispositivo em que aprovares tem de conseguir lá chegar.',
    'This one can.': 'Este consegue.',
    'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first: on Tailscale, a rule for that address and port.':
      'Este não obteve resposta agora mesmo. Primeiro é preciso pedir a quem gere o servidor que dê a este dispositivo acesso a esse endereço: no Tailscale, uma regra para esse endereço e essa porta.',
    'This one got no answer from it just now. Ask whoever runs the server to give this device access to that address first.':
      'Este não obteve resposta agora mesmo. Primeiro é preciso pedir a quem gere o servidor que dê a este dispositivo acesso a esse endereço.',
    'This contains your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.':
      'Isto contém o teu token. É mostrado <b>só desta vez</b>; se for exposto, revoga-se em Dispositivos e tokens. Para configurar outra app, fecha isto e liga de novo: cada app recebe o seu próprio token.',
    'This is your token. It is shown <b>only this once</b>; revoke it under Devices & tokens if it leaks. To set up another app, close this and connect again: each app gets its own token.':
      'Este é o teu token. É mostrado <b>só desta vez</b>; se for exposto, revoga-se em Dispositivos e tokens. Para configurar outra app, fecha isto e liga de novo: cada app recebe o seu próprio token.',
    'Nothing to copy but the address: once you approve, the connection appears under Devices & tokens, where you can remove it.':
      'Só há o endereço para copiar: depois de aprovares, a ligação aparece em Dispositivos e tokens, onde pode ser removida.',
    'Copy address': 'Copiar endereço',
    Copy: 'Copiar',
    'Copy config': 'Copiar configuração',
    'This creates a token named <b>{name}</b> and shows the setup for it. The token works for the coach only: it cannot manage your account or your other tokens. The coach connects to <code>{url}</code>, so the app has to be able to reach this address.':
      'Isto cria um token chamado <b>{name}</b> e mostra como configurá-lo. O token só serve para o treinador: não pode gerir a tua conta nem os teus outros tokens. O treinador liga-se a <code>{url}</code>, por isso a app tem de conseguir chegar a este endereço.',
    'Create token & show setup': 'Criar token e mostrar a configuração',
    'Select the text to copy': 'Seleciona o texto para copiar',
    'Claude (web, phone, desktop)': 'Claude (web, telemóvel, computador)',
    'Download the extension and open the file. Claude Desktop shows it with an Install button.':
      'Descarrega a extensão e abre o ficheiro. O Claude Desktop mostra-a com um botão Install.',
    'Install it. When it asks for settings, the server address is already filled in: paste the token below into Token.':
      'Instala-a. Quando pedir as definições, o endereço do servidor já vem preenchido: cola o token abaixo em Token.',
    'Start a new chat and ask “What did I run this week?”':
      'Inicia uma conversa nova e pergunta “O que corri esta semana?”',
    'Claude Desktop warns that an extension can access your computer, and lists the developer as unknown. That is expected for an extension installed from a file. This one reads no files: it only passes messages between Claude Desktop and this server.':
      'O Claude Desktop avisa que uma extensão pode aceder ao computador e indica o programador como desconhecido. É o esperado para uma extensão instalada a partir de um ficheiro. Esta não lê ficheiros: só passa mensagens entre o Claude Desktop e este servidor.',
    'Click “Open in Claude”. Claude shows its “Add custom connector” form with the name and the address below filled in: add it.':
      'Clica em “Abrir no Claude”. O Claude mostra o formulário “Add custom connector” com o nome e o endereço abaixo já preenchidos: adiciona-o.',
    'If the form does not open, do it by hand: in Claude, Settings → Connectors → “Add custom connector”, and paste the address below.':
      'Se o formulário não abrir, faz-se à mão: no Claude, Settings → Connectors → “Add custom connector”, e cola-se o endereço abaixo.',
    'Click Connect. Claude sends you to this server to sign in and approve, then back.':
      'Clica em Connect. O Claude envia-te para este servidor para iniciares sessão e aprovares, e depois de volta.',
    'That is all: the coach is now in Claude on the web, in the phone apps and in Claude Desktop.':
      'É tudo: o treinador passa a estar no Claude na web, nas apps do telemóvel e no Claude Desktop.',
    'Open in Claude': 'Abrir no Claude',
    'Claude connects from Anthropic’s servers, so this works only when the address below can be reached from the internet. For a server that is only on your home network or tailnet, pick Claude Desktop, which connects through an extension instead.':
      'O Claude liga-se a partir dos servidores da Anthropic, por isso só funciona quando o endereço abaixo é acessível a partir da internet. Para um servidor que só está na rede de casa ou na tailnet, escolhe o Claude Desktop, que se liga através de uma extensão.',
    'Run this in a terminal.': 'Corre isto num terminal.',
    'If it says "training" already exists, run "claude mcp remove training --scope user" and try again.':
      'Se disser que "training" já existe, corre "claude mcp remove training --scope user" e tenta de novo.',
    'Start Claude Code in any folder and ask “What did I run this week?”':
      'Inicia o Claude Code em qualquer pasta e pergunta “O que corri esta semana?”',
    'Open ~/.cursor/mcp.json (create it if it doesn’t exist).':
      'Abre ~/.cursor/mcp.json (cria o ficheiro se não existir).',
    'Paste the block below. If the file already has "mcpServers", add only the "training" entry inside it.':
      'Cola o bloco abaixo. Se o ficheiro já tiver "mcpServers", acrescenta só a entrada "training" lá dentro.',
    'Restart Cursor.': 'Reinicia o Cursor.',
    'Create .vscode/mcp.json in your workspace and paste the block below.':
      'Cria .vscode/mcp.json na tua área de trabalho e cola o bloco abaixo.',
    'VS Code asks for the token the first time the server starts. Paste the token shown underneath.':
      'O VS Code pede o token na primeira vez que o servidor arranca. Cola o token mostrado por baixo.',
    'Add a streamable-HTTP MCP server in your client with this address and header.':
      'Adiciona no teu cliente um servidor MCP do tipo streamable-HTTP com este endereço e este cabeçalho.',
    'Clients that run in the cloud can’t reach a server that is only on your private network.':
      'Os clientes que correm na cloud não conseguem chegar a um servidor que só está na tua rede privada.',

    // components/InviteModal.tsx, lib/reach.ts
    'Invite someone': 'Convidar alguém',
    'You get a link to send them. They pick their own username and password, and are then shown how to connect their phone and their coach. You never see their password.':
      'Recebes um link para enviar à pessoa. Ela escolhe o seu nome de utilizador e a sua palavra-passe, e vê depois como ligar o telemóvel e o treinador. Nunca vês a palavra-passe dela.',
    'Who is it for? (optional)': 'Para quem é? (opcional)',
    'Greets them by name, and tells your invitations apart while they wait.':
      'Serve para cumprimentar a pessoa pelo nome e para distinguir os convites enquanto esperam.',
    'Making the link…': 'A criar o link…',
    'Make the link': 'Criar o link',
    'Invitation for {name}': 'Convite para {name}',
    'Invitation link': 'Link de convite',
    'Send them this link, or let them scan the code with their phone’s camera. It opens a page where they pick a username and a password.':
      'Envia este link à pessoa, ou deixa-a ler o código com a câmara do telemóvel. Abre uma página onde escolhe um nome de utilizador e uma palavra-passe.',
    'This is a Tailscale address. Before the link opens for them, they need:':
      'Este é um endereço do Tailscale. Para que o link abra, a pessoa precisa de:',
    'This is a private address. Before the link opens for them, they need:':
      'Este é um endereço privado. Para que o link abra, a pessoa precisa de:',
    'Their part of this, written for them:': 'A parte que lhe cabe, escrita para ela:',
    'Could not copy': 'Não foi possível copiar',
    'Copy the link with instructions': 'Copiar o link com instruções',
    'Enter an address below to show the link to send.':
      'Falta indicar um endereço abaixo para mostrar o link a enviar.',
    'Works once · good until {date}': 'Funciona uma vez · válido até {date}',
    'Copy link': 'Copiar link',
    'Loopback invitation': 'Convite para o Loopback',
    'Share…': 'Partilhar…',
    'Server address in the link': 'Endereço do servidor no link',
    'The link opens this dashboard, so their device has to be able to reach this address. What that takes is listed above.':
      'O link abre este dashboard, por isso o dispositivo da pessoa tem de conseguir chegar a este endereço. O que isso exige está listado acima.',
    'The link opens this dashboard, so their device has to be able to reach this address. A public address asks nothing more of them. One that only works on your network or VPN needs their device on it.':
      'O link abre este dashboard, por isso o dispositivo da pessoa tem de conseguir chegar a este endereço. Um endereço público não lhe exige mais nada. Um que só funciona na tua rede ou VPN exige que o dispositivo dela esteja lá.',
    'The link is shown <b>only now</b>. If it gets lost, withdraw the invitation under Waiting invitations and make a new one. Making your own athlete account? <a>Open the link in this browser</a>.':
      'O link é mostrado <b>só agora</b>. Se se perder, retira-se o convite em Convites à espera e cria-se um novo. Estás a criar a tua própria conta de atleta? <a>Abrir o link neste browser</a>.',
    'Their device on the server’s network, or on a VPN that leads to it.':
      'O dispositivo na rede do servidor, ou numa VPN que lhe dê acesso.',
    'At home that is your own network. Over a VPN (WireGuard, ZeroTier and the like) it is that VPN set up on each of their devices and switched on, and let through to {host} on port {port}. Anywhere else the link does not open, and their phone cannot reach the server.':
      'Em casa, é a tua própria rede. Através de uma VPN (WireGuard, ZeroTier e semelhantes), é essa VPN configurada e ligada em cada um dos dispositivos da pessoa, com passagem para {host} na porta {port}. Em qualquer outro sítio o link não abre, e o telemóvel dela não chega ao servidor.',
    'Tailscale on every device they will use.': 'O Tailscale em todos os dispositivos que for usar.',
    'The phone the app runs on, and whatever opens this link: installed, signed in and switched on.':
      'O telemóvel onde corre a app e o dispositivo que abrir este link: instalado, com sessão iniciada e ligado.',
    'A place on your tailnet.': 'Um lugar na tua tailnet.',
    'Invite them on the Users page of the Tailscale admin console, or share the server’s device with them on the Machines page.':
      'Convida a pessoa na página Users da consola de administração do Tailscale, ou partilha com ela o dispositivo do servidor na página Machines.',
    'Access to {host} on port {port}.': 'Acesso a {host} na porta {port}.',
    'A tailnet starts out letting every device reach every other. If yours has rules of its own (Access controls in the admin console), add one for them: being on the tailnet is then not enough.':
      'À partida, uma tailnet deixa todos os dispositivos chegarem uns aos outros. Se a tua tiver regras próprias (Access controls na consola de administração), acrescenta uma para a pessoa: nesse caso não basta estar na tailnet.',
    'The same access to {host} on port {port}.': 'O mesmo acesso a {host} na porta {port}.',
    'An AI coach sends them to that address to sign in and approve it.':
      'Um treinador de IA envia a pessoa para esse endereço para iniciar sessão e aprová-lo.',
    'This is a Tailscale address, so the phone needs Tailscale installed, signed in and switched on. If the app still cannot connect, whoever runs the tailnet has to allow the phone to reach {host} on port {port}.':
      'Este é um endereço do Tailscale, por isso o telemóvel precisa do Tailscale instalado, com sessão iniciada e ligado. Se mesmo assim a app não conseguir ligar-se, quem gere a tailnet tem de permitir que o telemóvel chegue a {host} na porta {port}.',
    'This is a private address, so the phone connects only while it is on the server’s network, or on a VPN that leads to it.':
      'Este é um endereço privado, por isso o telemóvel só se liga enquanto estiver na rede do servidor, ou numa VPN que lhe dê acesso.',
    'The phone connects to this address, so it has to be able to reach it. A public address works from anywhere. One that only works on your network or VPN needs the phone on it.':
      'O telemóvel liga-se a este endereço, por isso tem de conseguir lá chegar. Um endereço público funciona em qualquer lado. Um que só funciona na tua rede ou VPN exige que o telemóvel esteja lá.',
    'You are invited to Loopback, a training log on a private server.':
      'Tens um convite para o Loopback, um diário de treino num servidor privado.',
    'The server is on a Tailscale network, so the link only opens once you are on it:':
      'O servidor está numa rede do Tailscale, por isso o link só abre quando estiveres nela:',
    '1. Install Tailscale on your phone, and on your computer if you will use that too.':
      '1. Instala o Tailscale no telemóvel, e no computador se também o fores usar.',
    '2. Sign in to Tailscale with the account that was invited to the network.':
      '2. Inicia sessão no Tailscale com a conta que foi convidada para a rede.',
    '3. Switch Tailscale on.': '3. Liga o Tailscale.',
    'The server is on a private network, so the link only opens while your device is on it: the same Wi-Fi as the server, or the VPN you were set up with, switched on.':
      'O servidor está numa rede privada, por isso o link só abre enquanto o teu dispositivo estiver nela: o mesmo Wi-Fi do servidor, ou a VPN que te configuraram, ligada.',
    'The link works once, until {date}. Open it and pick a username and a password:':
      'O link funciona uma vez, até {date}. Abre-o e escolhe um nome de utilizador e uma palavra-passe:',

    // screens/Users.tsx
    'Create an account by hand': 'Criar uma conta à mão',
    'You choose the username and the password and pass them on. An invitation lets someone choose their own; this is for another admin, or an account nobody will open a link for.':
      'Escolhes o nome de utilizador e a palavra-passe e passas ambos à pessoa. Um convite deixa cada um escolher os seus; isto serve para outro administrador, ou para uma conta para a qual ninguém vai abrir um link.',
    'Display name': 'Nome a apresentar',
    Role: 'Função',
    'Password (min {n} characters)': 'Palavra-passe (mínimo de {n} caracteres)',
    'Create account': 'Criar conta',
    'Reset password': 'Repor palavra-passe',
    'Set a new password for <b>{name}</b>. Their devices stay logged in — only the password changes.':
      'Define uma nova palavra-passe para <b>{name}</b>. Os dispositivos mantêm a sessão iniciada — só muda a palavra-passe.',
    'Set password': 'Definir palavra-passe',
    'No tokens — no device is logged in for this account.':
      'Sem tokens — nenhum dispositivo tem sessão iniciada nesta conta.',
    'Revoke “{name}” for {user}?': 'Revogar “{name}” de {user}?',
    'The device using this token stops authenticating immediately. They can log in again on that device to re-add it.':
      'O dispositivo que usa este token deixa de conseguir autenticar-se de imediato. Volta a ficar ligado quando a pessoa iniciar sessão de novo nesse dispositivo.',
    'sync {workout} · health {health}': 'sinc. {workout} · saúde {health}',
    recovery: 'recuperação',
    body: 'corpo',
    activity: 'atividade',
    nutrition: 'nutrição',
    'training only': 'só treino',
    'shares {list}': 'partilha {list}',
    'shares {list} · not reported': 'partilha {list} · não comunicado',
    'Waiting invitations': 'Convites à espera',
    'For {name}': 'Para {name}',
    Invitation: 'Convite',
    'made by {name} {when} · not used yet · good until {date}':
      'criado por {name} {when} · ainda não usado · válido até {date}',
    Withdraw: 'Retirar',
    'Withdraw the invitation for {name}?': 'Retirar o convite para {name}?',
    'Withdraw this invitation?': 'Retirar este convite?',
    'Its link stops working at once. Whoever still opens it is told the invitation is no longer valid.':
      'O link deixa de funcionar de imediato. Quem ainda o abrir fica a saber que o convite já não é válido.',
    'The account is removed, and invitation links this admin made that are still waiting stop working.':
      'A conta é removida, e os links de convite criados por este administrador que ainda estão à espera deixam de funcionar.',
    'The account is removed with anything stored for it. It holds no workouts.':
      'A conta é removida com tudo o que estiver guardado para ela. Não tem treinos.',
    'User management': 'Gestão de utilizadores',
    'household accounts': 'contas do agregado',
    'Household members': 'Membros do agregado',
    'Create by hand': 'Criar à mão',
    'Loading members…': 'A carregar os membros…',
    Tokens: 'Tokens',
    'Last seen': 'Última atividade',
    Status: 'Estado',
    Actions: 'Ações',
    You: 'Tu',
    "Show this member's tokens": 'Mostrar os tokens deste membro',
    Active: 'Ativo',
    Off: 'Inativo',
    'This account can be looked at and not changed': 'Esta conta pode ser vista, mas não alterada',
    Deactivate: 'Desativar',
    Reactivate: 'Reativar',
    'Deactivating a member revokes all their tokens — their devices stop authenticating immediately. A deactivated account keeps its data and can be reactivated, or deleted for good. Nobody can register on their own: an account is made here, or by someone you gave an invitation link.':
      'Desativar um membro revoga todos os seus tokens — os dispositivos deixam de conseguir autenticar-se de imediato. Uma conta desativada mantém os dados e pode ser reativada, ou eliminada de vez. Ninguém se pode registar por conta própria: uma conta é criada aqui, ou por alguém a quem deste um link de convite.',
    'Delete {name} for good?': 'Eliminar {name} de vez?',
    'This cannot be undone. The username <b>{username}</b> becomes free for a new account. Backups made before now still hold the account until they are replaced by newer ones.':
      'Isto não pode ser desfeito. O nome de utilizador <b>{username}</b> fica livre para uma nova conta. As cópias de segurança feitas até agora continuam a ter a conta até serem substituídas por outras mais recentes.',
    'Delete for good': 'Eliminar de vez',
    'Deactivate {name}?': 'Desativar {name}?',
    'All their tokens are revoked — every device stops authenticating immediately. Their data is kept and the account can be reactivated later, or deleted for good.':
      'Todos os tokens são revogados — todos os dispositivos deixam de conseguir autenticar-se de imediato. Os dados são mantidos e a conta pode ser reativada mais tarde, ou eliminada de vez.',

    // screens/System.tsx
    unknown: 'desconhecido',
    admin: 'admin',
    '{who} connected a phone with a QR code ({device})': '{who} ligou um telemóvel com um código QR ({device})',
    '{who} connected a phone with a QR code': '{who} ligou um telemóvel com um código QR',
    '{who} signed in ({device})': '{who} iniciou sessão ({device})',
    '{who} signed in': '{who} iniciou sessão',
    'A QR code for the phone app was refused (expired, used or unknown)':
      'Um código QR para a app do telemóvel foi recusado (expirado, usado ou desconhecido)',
    'Failed login for “{who}”': 'Início de sessão falhado para “{who}”',
    'Login rate limit tripped': 'Limite de tentativas de início de sessão atingido',
    'Phone QR code rate limit tripped': 'Limite de tentativas do código QR do telemóvel atingido',
    'Invitation link rate limit tripped': 'Limite de tentativas do link de convite atingido',
    'Assistant sign-in rate limit tripped': 'Limite de tentativas de início de sessão do assistente atingido',
    'Sign-in rate limit tripped': 'Limite de tentativas de autenticação atingido',
    '{who} changed their password': '{who} alterou a sua palavra-passe',
    "{actor} reset {who}'s password": '{actor} repôs a palavra-passe de {who}',
    '{who} created token “{name}”': '{who} criou o token “{name}”',
    '{who} created token': '{who} criou um token',
    "{actor} revoked {who}'s token “{name}”": '{actor} revogou o token “{name}” de {who}',
    "{actor} revoked {who}'s token": '{actor} revogou um token de {who}',
    '{who} revoked token “{name}”': '{who} revogou o token “{name}”',
    '{who} revoked token': '{who} revogou um token',
    '{who} joined with an invitation from {actor}': '{who} entrou com um convite de {actor}',
    '{actor} created account {who} (admin)': '{actor} criou a conta {who} (administrador)',
    '{actor} created account {who}': '{actor} criou a conta {who}',
    '{actor} made an invitation link for {name}': '{actor} criou um link de convite para {name}',
    '{actor} made an invitation link': '{actor} criou um link de convite',
    '{actor} withdrew an invitation for {name}': '{actor} retirou um convite para {name}',
    '{actor} withdrew an invitation': '{actor} retirou um convite',
    'An invitation link was refused (used, withdrawn, expired or unknown)':
      'Um link de convite foi recusado (usado, retirado, expirado ou desconhecido)',
    '{actor} deactivated {who}': '{actor} desativou {who}',
    '{actor} reactivated {who}': '{actor} reativou {who}',
    '{actor} deleted account {who} (admin)': '{actor} eliminou a conta {who} (administrador)',
    '{actor} deleted account {who}': '{actor} eliminou a conta {who}',
    '{actor} made {who} read-only': '{actor} pôs {who} só de leitura',
    '{actor} let {who} make changes again': '{actor} voltou a deixar {who} fazer alterações',
    'First-run setup — admin account “{who}” created': 'Configuração inicial — conta de administrador “{who}” criada',
    "{who}'s coach token “{name}” was refused outside the coach ({what})":
      'O token de treinador “{name}” de {who} foi recusado fora do treinador ({what})',
    "{who}'s coach token “{name}” was refused outside the coach":
      'O token de treinador “{name}” de {who} foi recusado fora do treinador',
    "{who}'s coach token was refused outside the coach ({what})":
      'Um token de treinador de {who} foi recusado fora do treinador ({what})',
    "{who}'s coach token was refused outside the coach":
      'Um token de treinador de {who} foi recusado fora do treinador',
    "{who}'s token “{name}” rejected — expired": 'Token “{name}” de {who} rejeitado — expirado',
    "{who}'s token rejected — expired": 'Token de {who} rejeitado — expirado',
    "{who}'s token “{name}” rejected — account inactive": 'Token “{name}” de {who} rejeitado — conta inativa',
    "{who}'s token rejected — account inactive": 'Token de {who} rejeitado — conta inativa',
    'Rejected unknown token (…{hint})': 'Token desconhecido rejeitado (…{hint})',
    'Rejected unknown token': 'Token desconhecido rejeitado',
    'backups · database · auth activity': 'cópias de segurança · base de dados · atividade de autenticação',
    'Loading system status…': 'A carregar o estado do sistema…',
    'Database backup': 'Cópia de segurança da base de dados',
    'none found': 'nenhuma encontrada',
    "no dumps in the mounted backup directory — see the README's Backups section":
      'não há dumps no diretório de cópias de segurança montado — ver a secção Backups do README',
    'Backing up…': 'A fazer a cópia…',
    'Back up now': 'Fazer cópia agora',
    Database: 'Base de dados',
    'v{version} · migration {migration}': 'v{version} · migração {migration}',
    'Auth activity': 'Atividade de autenticação',
    'Loading activity…': 'A carregar a atividade…',
    'No auth events recorded yet.': 'Ainda não há eventos de autenticação registados.',
    'from {ip}': 'de {ip}',

    // lib/api.ts
    Unauthorized: 'Não autorizado',
    'Request failed ({status})': 'O pedido falhou ({status})',

    // components/ui.tsx
    Conflict: 'Conflito',
    'Something went wrong': 'Algo correu mal',
    Cancel: 'Cancelar',
    'Working…': 'A processar…',

    // components/PlanSummary.tsx, lib/planSummary.ts
    'Extra workouts': 'Treinos extra',
    'Distance per week · {unit}': 'Distância por semana · {unit}',
    'Time per week': 'Tempo por semana',
    'Week {n}': 'Semana {n}',
    'Longest workout': 'Treino mais longo',
    'Distance in a week': 'Distância numa semana',
    Progress: 'Progresso',
    'Start is the first week with a workout and end the last full week. VO2 max is the first and last reading, resting heart rate the average of the first and last seven days.':
      'O início é a primeira semana com um treino e o fim a última semana completa. O VO2 máx. é a primeira e a última leitura, e a FC em repouso a média dos primeiros e dos últimos sete dias.',
    Injury: 'Lesão',
    Illness: 'Doença',
    'still going on': 'ainda em curso',
    'What became of the goals': 'O que foi feito dos objetivos',
    'Your wrap-up': 'O teu balanço',
    'How it went': 'Como correu',
    'Stopped early: it was planned to run until {date}.': 'Terminou mais cedo: estava previsto até {date}.',
    'No workouts were recorded in the days of this plan.': 'Não foi registado nenhum treino nos dias deste plano.',
    Setbacks: 'Contratempos',
    'Your coach has not written a review of this plan. Ask them to look back on it with you and save one.':
      'O treinador ainda não escreveu uma avaliação deste plano. Pede-lhe para o rever contigo e guardar uma.',
    'Coach’s review': 'Avaliação do treinador',
    'Remove this review?': 'Remover esta avaliação?',
    'This takes your coach’s review off this plan, here and in the phone app, with what it says about the goals. The plan itself stays as it is, and your coach can write a new one.':
      'Isto retira a avaliação do treinador deste plano, aqui e na app do telemóvel, com o que diz sobre os objetivos. O plano fica como está, e o treinador pode escrever uma nova.',
    'Workouts in a week': 'Treinos numa semana',
    'Reached in week {week} · best {best}': 'Atingido na semana {week} · máximo {best}',
    'Best {best}, in week {week}': 'Máximo {best}, na semana {week}',

    // the Garmin watch: components/ConnectGarminWatchModal.tsx, lib/garminWatch.ts
    'A Garmin watch only connects to an address that starts with https://. Enter one, or set up HTTPS for this server first.': 'Um relógio Garmin só se liga a um endereço que comece por https://. Indica um, ou configura primeiro o HTTPS neste servidor.',
    'This address only works on your own network or VPN, so the phone has to be on it. Whether Garmin Connect then reaches the server has not been tested; a public address is the safer choice.': 'Este endereço só funciona na tua rede ou VPN, por isso o telemóvel tem de estar lá. Não foi testado se o Garmin Connect chega então ao servidor; um endereço público é a escolha mais segura.',
    'The watch reaches the server through Garmin Connect on your phone, so the phone has to be able to open this address.': 'O relógio chega ao servidor através do Garmin Connect no telemóvel, por isso o telemóvel tem de conseguir abrir este endereço.',
    'Connect a Garmin watch': 'Ligar um relógio Garmin',
    'The Loopback app on the watch shows your planned sessions from yesterday to a week ahead, and you open one there to train with it. It is a beta: it has not been tried on every watch.': 'A app Loopback no relógio mostra as sessões planeadas desde ontem até daqui a uma semana, e abres uma lá para treinar com ela. É uma versão beta: não foi experimentada em todos os relógios.',
    'Install the Loopback app on your watch.': 'Instala a app Loopback no relógio.',
    'Open the settings of that app in Garmin Connect on your phone.': 'Abre as definições dessa app no Garmin Connect, no telemóvel.',
    'Copy the server address and the watch token into them, and save.': 'Copia para lá o endereço do servidor e o token do relógio, e guarda.',
    'Server address': 'Endereço do servidor',
    'Watch token': 'Token do relógio',
    'It is shown <b>only this once</b>. Revoke it under Devices & tokens to disconnect the watch.': 'É mostrado <b>só desta vez</b>. Revoga-o em Dispositivos e tokens para desligar o relógio.',
    'This creates a token for the watch. It can read your planned sessions and nothing else. You type it into Garmin Connect, so Garmin stores it with the settings of the app.': 'Isto cria um token para o relógio. Pode ler as sessões planeadas e mais nada. É escrito no Garmin Connect, por isso a Garmin guarda-o com as definições da app.',
    Beta: 'Beta',
    'optional · your planned sessions in the Loopback app on the watch': 'opcional · as sessões planeadas na app Loopback do relógio',
    'Garmin watch': 'Relógio Garmin',
    'Can read your planned sessions and nothing else.': 'Pode ler as sessões planeadas e mais nada.',
    'Watch only': 'Só relógio',
    "{who}'s watch token “{name}” was refused outside the watch app ({what})": 'O token de relógio “{name}” de {who} foi recusado fora da app do relógio ({what})',
  },
  contexts: {
    // A reason is "o motivo"; an activity, as in `strings`, is "a atividade".
    reason: { Other: 'Outro' },
    // Counted sessions: "sessões saltadas".
    sessions: { Skipped: 'Saltadas' },
    // An app is "a app"; a group of plans is "os planos".
    app: { Other: 'Outra' },
    plans: { Upcoming: 'Futuros' },
    // Notes are "as notas"; a migration is "a migração".
    notes: { All: 'Todas' },
    migration: { unknown: 'desconhecida' },
    // What became of a plan's goal.
    goal: { Met: 'Atingido', 'Partly met': 'Atingido em parte', Missed: 'Não atingido' },
    // Columns of the Progress table: a figure at the start, at its best, at the end.
    progress: { Start: 'Início', Best: 'Melhor', End: 'Fim' },
  },
  plurals: {
    // components/GarminCard.tsx
    '{n} workout so far': { one: '{n} treino até agora', other: '{n} treinos até agora' },
    // screens/Settings.tsx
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
    'Harder than the watch estimated ({n} point).': {
      one: 'Mais difícil do que o relógio estimou ({n} ponto).',
      other: 'Mais difícil do que o relógio estimou ({n} pontos).',
    },
    'Easier than the watch estimated ({n} point).': {
      one: 'Mais fácil do que o relógio estimou ({n} ponto).',
      other: 'Mais fácil do que o relógio estimou ({n} pontos).',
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
    'Daily macronutrient grams for the last {n} logged day': {
      one: 'Gramas de macronutrientes do último {n} dia registado',
      other: 'Gramas de macronutrientes por dia nos últimos {n} dias registados',
    },
    '{balance} kcal/day over {n} paired day': {
      one: '{balance} kcal/dia em {n} dia comparado',
      other: '{balance} kcal/dia em {n} dias comparados',
    },
    '{active} active + {resting} resting, over {n} day': {
      one: '{active} ativa + {resting} em repouso, em {n} dia',
      other: '{active} ativa + {resting} em repouso, em {n} dias',
    },
    'Averaged over the {n} day with both a complete intake and a complete burn': {
      one: 'Média do {n} dia com a ingestão e o gasto completos',
      other: 'Média dos {n} dias com a ingestão e o gasto completos',
    },
    '{n} night recorded': { one: '{n} noite registada', other: '{n} noites registadas' },
    'Stages from {n} night': { one: 'Fases de {n} noite', other: 'Fases de {n} noites' },
    // components/SleepTimesChart.tsx
    'Usually asleep at {asleep} (± {asleepSpread} min) and awake at {awake} (± {awakeSpread} min), over {n} night.':
      {
        one: 'Hora habitual de adormecer: {asleep} (± {asleepSpread} min). Hora habitual de acordar: {awake} (± {awakeSpread} min). Em {n} noite.',
        other: 'Hora habitual de adormecer: {asleep} (± {asleepSpread} min). Hora habitual de acordar: {awake} (± {awakeSpread} min). Em {n} noites.',
      },
    '{n} day recorded': { one: '{n} dia registado', other: '{n} dias registados' },
    '{n} day of metrics in range': {
      one: '{n} dia de métricas no intervalo',
      other: '{n} dias de métricas no intervalo',
    },
    '{n} active · what your coach remembers': {
      one: '{n} ativa · o que o treinador recorda',
      other: '{n} ativas · o que o treinador recorda',
    },
    '{n} finding': { one: '{n} observação', other: '{n} observações' },
    '{n} active': { one: '{n} ativo', other: '{n} ativos' },
    '{n} hard': { one: '{n} intenso', other: '{n} intensos' },
    '{n} critical · {total} total': {
      one: '{n} crítico · {total} no total',
      other: '{n} críticos · {total} no total',
    },
    '{n} scheduled': { one: '{n} agendada', other: '{n} agendadas' },
    'Summary · {n} left': { one: 'Resumo · resta {n}', other: 'Resumo · restam {n}' },
    '{n} future': { one: '{n} futuro', other: '{n} futuros' },
    '{n} plan': { one: '{n} plano', other: '{n} planos' },
    '{actor} deleted account {who} (admin) and its {count} workout': {
      one: '{actor} eliminou a conta {who} (administrador) e o seu {count} treino',
      other: '{actor} eliminou a conta {who} (administrador) e os seus {count} treinos',
    },
    '{actor} deleted account {who} and its {count} workout': {
      one: '{actor} eliminou a conta {who} e o seu {count} treino',
      other: '{actor} eliminou a conta {who} e os seus {count} treinos',
    },
    '{n} kept': { one: '{n} guardada', other: '{n} guardadas' },
    '{n} health day': { one: '{n} dia de saúde', other: '{n} dias de saúde' },
    '{n} user': { one: '{n} utilizador', other: '{n} utilizadores' },
    'The account is removed with everything stored for it: {count} workout, health data, plans, notes, shoes and settings.': {
      one: 'A conta é removida com tudo o que está guardado para ela: {count} treino, dados de saúde, planos, notas, sapatilhas e definições.',
      other: 'A conta é removida com tudo o que está guardado para ela: {count} treinos, dados de saúde, planos, notas, sapatilhas e definições.',
    },
    // components/PlanSummary.tsx, lib/planSummary.ts
    '{n} star out of 5': { one: '{n} estrela em 5', other: '{n} estrelas em 5' },
    '{n} week': { one: '{n} semana', other: '{n} semanas' },
  },
}
