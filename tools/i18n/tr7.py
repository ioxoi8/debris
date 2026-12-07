# Запуски и экскурсия (декабрь 2026)
D = {
 'Запуски':'Launches','Ближайшие запуски':'Upcoming launches','Сближения, сход с орбиты и запуски':'Conjunctions, reentries and launches',
 'подтверждён':'confirmed','ждёт подтверждения':'to be confirmed','дата не определена':'date not set','задержан':'on hold','в полёте':'in flight',
 'успешно':'success','авария':'failure','частичная неудача':'partial failure','ждём итогов':'awaiting results','не раньше':'no earlier than',
 'связь':'communications','наблюдение Земли':'Earth observation','военный или секретный':'military or classified','навигация':'navigation',
 'снабжение станции':'station resupply','пилотируемый полёт':'crewed flight','туристический полёт':'tourist flight','исследование планет':'planetary science',
 'астрофизика':'astrophysics','изучение Солнца':'solar physics','испытание техники':'technology test','испытательный полёт':'test flight',
 'попутный запуск':'rideshare','автоматическая экспедиция':'robotic mission','исследование Луны':'lunar exploration','назначение не раскрыто':'purpose not disclosed',
 'низкая орбита':'low orbit','солнечно-синхронная':'sun-synchronous','полярная':'polar','переходная к геостационарной':'geostationary transfer',
 'геостационарная':'geostationary','средняя орбита':'medium orbit','высокоэллиптическая':'highly elliptical','очень низкая орбита':'very low orbit',
 'к МКС':'to the ISS','к Луне':'to the Moon','суборбитальный':'suborbital','«Молния»':'Molniya','вокруг Солнца':'heliocentric','орбита не раскрыта':'orbit not disclosed',
 'груз не раскрыт':'payload not disclosed','назначение и орбита не раскрыты':'purpose and orbit not disclosed','CASC (Китай)':'CASC (China)','Данные':'Data','получено':'fetched',
 'Расписание запусков меняется постоянно: переносы на часы и дни — обычное дело. «Подтверждён» — дата и время назначены, «ждёт подтверждения» — ориентировочно, «дата не определена» — запуск в планах, но день неизвестен (тогда ставят конец месяца). Время — по часам вашего устройства. Щелчок по строке — на глобусе стартовая площадка.':
 'Launch schedules change all the time: slips of hours or days are routine. “Confirmed” means the date and time are set, “to be confirmed” is tentative, “date not set” means the launch is planned but the day is unknown (the end of the month is shown). Times are in your device\'s clock. Click a row to see the launch pad on the globe.',
 'Нет файла с запусками (data/launches.json). Его готовит tools/prepare_launches.py — запускается вместе с update_data.py.':'No launches file (data/launches.json). It is made by tools/prepare_launches.py, which runs as part of update_data.py.',
 'Список получен':'List fetched','и мог устареть — обновите данные скриптом deploy/update_data.py.':'and may be out of date — refresh the data with deploy/update_data.py.',
 'Все запуски из файла уже прошли.':'All launches in the file have already happened.',
 'Экскурсия':'Tour','Экскурсия по интерфейсу':'Interface tour','Пропустить':'Skip','Назад':'Back','Далее':'Next','Начать':'Start',
 'Debris — всё, что летает вокруг Земли':'Debris — everything that flies around the Earth',
 'Каждая точка — настоящий объект из каталога: работающие спутники, мёртвые, ступени ракет и обломки. Цвет показывает тип. Экскурсия — меньше минуты, её можно пропустить и вернуться к ней кнопкой «?».':'Every dot is a real object from the catalog: working satellites, dead ones, rocket stages and debris. The colour shows the type. The tour takes less than a minute; you can skip it and come back with the “?” button.',
 'Глобус':'The globe',
 'Тяните мышью или пальцем — глобус вращается, колесо или два пальца — приближение. Щелчок по точке открывает карточку: что это за объект, чей он, на какой орбите и когда запущен.':'Drag with the mouse or a finger to spin the globe; the wheel or two fingers zoom. Click a dot to open its card: what the object is, whose it is, its orbit and launch date.',
 'Поиск':'Search','Название или номер NORAD: МКС, Hubble, 25544. Клавиша / ставит курсор сюда.':'A name or NORAD number: ISS, Hubble, 25544. The / key puts the cursor here.',
 'Фильтры':'Filters','Тип объекта, страна, оператор, орбита и группировки вроде Starlink. Всё лишнее можно скрыть — счётчик сверху сразу пересчитается.':'Object type, country, operator, orbit and constellations such as Starlink. Hide whatever you do not need — the counter at the top updates right away.',
 'Разделы':'Sections','Что пролетает над вами, крупнейшие разрушения на орбите, игра «Орбитальный уборщик», прогноз и тепловая карта, опасные сближения, сход с орбиты, сценарии, вид с МКС и ближайшие запуски.':'What is passing over you, the biggest breakups in orbit, the “Orbital cleaner” game, the forecast and heat map, close approaches, reentries, scenarios, the view from the ISS and upcoming launches.',
 'Машина времени':'Time machine','Ползунок — год: сколько всего было на орбите тогда. Кнопка ▶ проигрывает историю с первого спутника в 1957 году.':'The slider is the year: how much was in orbit then. The ▶ button plays the history from the first satellite in 1957.',
 'Время и вид':'Time and view','Часы глобуса и скорость движения спутников, вид на низкую орбиту или на всю Землю, фото или схема, облака и качество графики.':'The globe clock and how fast satellites move, a view of low orbit or the whole Earth, photo or map style, clouds and graphics quality.',
 'Управление':'Controls','Приблизить и отдалить, сбросить вид, звук (клавиша M) и ссылка на текущий вид, чтобы им поделиться. «?» снова запустит экскурсию.':'Zoom in and out, reset the view, sound (M key) and a link to the current view to share it. “?” starts this tour again.',
 'Готово':'Done','Для начала попробуйте «Что надо мной» — узнаете, что пролетает над вашим городом, — или найдите МКС через поиск.':'To start, try “What is above me” to see what passes over your city, or find the ISS with search.',
}
D.update({
 'Расписание запусков пока не загружено.':'The launch schedule is not available yet.',
 'и мог устареть.':'and may be out of date.',
 'Расчёт сближений пока не загружен.':'Close-approach data is not available yet.',
 '. Новый появится после обновления данных.':'. A new one will appear after the next data update.',
 'Новый появится после обновления данных.':'A new one will appear after the next data update.',
 'Оценка схода с орбиты пока не загружена.':'Reentry estimates are not available yet.',
})
D.update({
 '«Стрела-1М»':'Strela-1M','«Стрела-2М»':'Strela-2M','«Стрела-3» / «Гонец»':'Strela-3 / Gonets','«Парус» / «Цикада»':'Parus / Tsikada','«Молния»':'Molniya','«Метеор»':'Meteor',
 'Globalstar второго поколения':'second-generation Globalstar','Globalstar первого поколения':'first-generation Globalstar','Iridium первого поколения':'first-generation Iridium',
 'реактор «Бук» спутника УС-А':'Buk reactor of a US-A satellite',
})
D.update({'Код для встраивания':'Embed code','Код для сайта':'Code for your site','Код скопирован':'Code copied','открыть полностью ↗':'open full version ↗',
 'Debris Globe — объекты на орбите Земли':'Debris Globe — objects in Earth orbit'})
D.update({'спутник плоской компоновки (типовая модель)':'flat-panel satellite (typical model)','навигационный спутник GPS':'GPS navigation satellite','навигационный спутник Galileo':'Galileo navigation satellite','навигационный спутник «Бэйдоу»':'BeiDou navigation satellite','«Око»':'Oko'})
D.update({'Страница объекта':'Object page','Вся серия:':'Whole series:','Каталог объектов':'Object catalog'})
D.update({'Поделиться результатом':'Share result','Ещё попытка':'Try again','Таблица дня':"Today's table",'Сегодня ещё никто не прошёл — станьте первым.':'Nobody has finished it today yet — be the first.',
 'новое каждый день':'new every day','ваш результат':'your result','Одно и то же задание у всех игроков — общая таблица дня ниже.':"Every player gets the same task — today's shared table is below.",
 'Одно и то же задание у всех игроков.':'Every player gets the same task.','Результат скопирован — вставьте его в чат.':'Result copied — paste it into a chat.',
 'Задание дня выполнено:':'Daily challenge complete:','очков (бонус за оставшееся топливо +':'points (bonus for fuel left +','). Нажмите «Поделиться результатом».':'). Press “Share result”.'})
