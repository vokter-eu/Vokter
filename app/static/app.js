(function(){
  const $ = id => document.getElementById(id);

  const T={
    en:{
      onDevice:"On your device", settings:"Settings", send:"Send", stopGen:"Stop generating", speak:"Speak", addDoc:"Add a document or image (reads text)",
      askImage:"Ask about an image", visionStaged:"Ask a question about this image…",
      visionDownload:"One-time download to enable asking about images", visionDownloading:"Downloading the vision model",
      visionReady:"Vision model ready — attach an image to ask about it.", visionDlFail:"Couldn't download the vision model.",
      emptyTitle:"Hello. I'm yours.", emptyBody:"Only you and your agent are here. Nothing leaves this machine.",
      chipDoc:"Read a document with me", chipWhat:"What can you do?", placeholder:"Message your agent…",
      listening:"Listening…", listeningBody:"Take your time. I'm hearing you on this device only.", readAloud:"Read aloud", stopAloud:"Stop", speaking:"Generating…",
      copyMsg:"Copy", copied:"Copied",
      reading:"Reading…", readDone:"Read · {n|passage|passages}, kept on your disk", readFail:"Couldn't read it",
      readingImg:"Reading text from image…", readImgDone:"Read text · {n|passage|passages}, kept on your disk",
      noReach:"I can't reach your agent. Make sure Vokter is running on this machine, then try again.",
      serverErr:"Something went wrong.", noReachShort:"Couldn't reach your agent",
      replyInterrupted:"Reply interrupted — unfinished",
      historyUnavailable:"I couldn’t read this conversation’s earlier messages — nothing has been deleted.",
      wakingModel:"Waking up the model — the first reply takes longer than the rest.",
      settingsNote:"Everything here stays on your machine. You're in control of all of it.",
      rowDocuments:"Documents", rowEmail:"Email", rowWeb:"Web access", rowTasks:"Scheduled tasks",
      rowVoice:"Voice", rowModel:"Model & tone", rowSafety:"Vokter's rules", rowLanguage:"Language", soon:"Soon",
      rowMemory:"Memory",
      memIntro:"What Vokter remembers about you. It all lives on your machine — you decide what it keeps.",
      memAlwaysOn:"Always-on", memAsNeeded:"As-needed", memAsNeededNote:"Brought up only when they're relevant.",
      memBudget:"{used} of {limit} tokens", memBudgetNote:"Always-on facts go into every message. When this fills, Vokter moves the oldest ones to as-needed — nothing is deleted. Health facts and anything you pin stay on regardless.",
      memPin:"Keep always-on", memUnpin:"Move to as-needed", memProtected:"Protected", memHealthNote:"Health — always kept",
      memEdit:"Edit", memEditSave:"Save", memEditCancel:"Cancel",
      memAddPh:"Tell Vokter something to remember…", memAdd:"Remember",
      memMoved:"Moved {n} older fact(s) to as-needed — still saved, used when relevant.",
      memPinnedToast:"Kept always-on.", memUnpinnedToast:"Moved to as-needed.", memSaved:"Saved.", memDeletedToast:"Forgotten.",
      memDeleteConfirm:"Permanently forget “{fact}”?",
      memForgetAll:"Forget everything about me", memForgetAllConfirm:"Permanently forget everything Vokter knows about you?", memForgetAllConfirm2:"This deletes all {n} fact(s) for good. Continue?", memForgotAll:"Forgot everything ({n}).",
      memSearchPh:"Search memory…", memEmpty:"Vokter doesn't know anything about you yet. Tell it in chat (\"remember that…\") or add something here.", memNoMatch:"No matching facts.",
      memDesktopOnly:"Your memory is available only in the Vokter desktop app.",
      rowPeople:"People",
      peopleIntro:"People Vokter has connected from what you've told it. It links facts that NAME someone, plus simple relations it can read directly (like “daughter” or “attends”). It won't yet connect mentions by “she/he” or implied references.",
      peopleEmpty:"Vokter hasn't connected anyone yet. Tell it about people in chat (e.g. “my daughter Emma…”) and they'll appear here.",
      peopleConnections:"Known connections",
      peopleUnlinkAria:"This fact isn't about them",
      peopleUnlinkConfirm:"Unlink “{fact}” from {name}? The fact itself is kept.",
      peopleUnlinkedToast:"Unlinked.",
      peopleMerge:"Merge into…",
      peopleMergeConfirm:"Merge {from} into {into}? Their facts and connections combine under {into}.",
      peopleMergedToast:"Merged.",
      peopleDesktopOnly:"People are available only in the Vokter desktop app.",
      rowBackup:"Backup & recovery",
      bkIntro:"Back up your whole Vokter — memory, identity, everything — encrypted, to a file you keep. You hold the recovery phrase; Vokter never sees it.",
      bkWarn:"If you lose this phrase AND your computer, your Vokter cannot be recovered — we never hold your key. Write it down and keep it safe.",
      bkSetupTitle:"1 · Set up your recovery phrase",
      bkWordsNote:"12 words (default) or 24 words — both fully secure, 24 is just longer.",
      bkW12:"12 words", bkW24:"24 words",
      bkGenerate:"Create recovery phrase",
      bkPhraseTitle:"Write these words down, in order, and keep them safe. This is the only way to recover your Vokter.",
      bkWrote:"I wrote it down and stored it safely",
      bkFinish:"Finish setup", bkReady:"✓ Recovery is set up.",
      bkExportTitle:"2 · Export a backup",
      bkExportNote:"Save it to your own USB stick or a folder your cloud (Drive/Dropbox/NAS) syncs — Vokter never uploads it, the provider only ever sees ciphertext.",
      bkExportPh:"Where to save (e.g. /home/you/vokter-backup.db)",
      bkExport:"Export backup now", bkExported:"✓ Backup saved — verified it decrypts.",
      bkRestoreTitle:"Restore on a new machine",
      bkRestoreIntro:"New computer? Install Vokter, pick your backup file, and enter your phrase.",
      bkRestorePathPh:"Path to your backup file", bkRestorePhrasePh:"Your 12 or 24 recovery words",
      bkRestoreCheck:"Check this phrase + backup", bkRestoreOk:"✓ This phrase opens this backup (from {date}).",
      bkRestoreNow:"Restore this backup now", bkRestoreWarn:"This replaces everything on this Vokter with the backup and restarts. Do this on a new or empty install — it can’t be undone.",
      bkRestoreConfirm:"Replace this Vokter with the backup from {date}? Everything currently here is overwritten. This cannot be undone.",
      bkRestoring:"Restoring… Vokter will restart.", bkRestoreFail:"Restore couldn’t start — {msg}",
      bkSetupFirst:"Set up a recovery phrase first.", bkDesktopOnly:"Backup is available only in the Vokter desktop app.",
      docDeleteConfirm:"Delete “{doc}” and everything your agent learned from it?", safetyBannerBad:"⚠ Safety rules failed to load — every guarded action is blocked or needs confirmation until this is fixed.",
      noteEmail:"Connect an inbox — indexed on this machine, never uploaded.",
      noteWeb:"Choose which sites your agent may visit.",
      noteTasks:"Let your agent work on a routine and report back.",
      noteVoice:"Speak and listen, fully on-device. Full controls are coming to this screen.",
      noteModel:"Choose how your agent thinks and sounds.",
      docsEmpty:"No documents yet. Attach one from the chat and your agent will read it — all on your disk.",
      passages:"{n|passage|passages}", deleted:"Deleted — document and its memory", loading:"Loading…",
      couldntCatch:"Couldn't catch that", micPerm:"Microphone permission needed", voiceUnavail:"Voice isn't available right now",
      dlVoice:"Getting voice", dlStt:"Getting speech model", voiceNoLang:"No local voice for this language yet", voiceNothing:"Nothing to read aloud",
      voiceConvo:"Voice conversation", vmPrepare:"Getting ready…", vmThink:"Thinking…", vmThinkBody:"Working out a reply.",
      vmSpeak:"Speaking…", vmSpeakBody:"Talk any time to interrupt.", vmHeadphones:"Tip: use headphones for the best results.",
      vmSlow:"Live voice may be slow on this computer.", vmAutoNudge:"Pick a language in Settings for the clearest voice.",
      rowVoiceTts:"Voice (speaking)", rowVoiceStt:"Speech-to-text (listening)", voiceNote:"Voice runs entirely on your machine. Models download once from Vokter's own servers.",
      voiceReady:"Installed ✓", voiceAbsent:"Not downloaded", voiceGet:"Download", voiceGetting:"Downloading…",
      voiceLangsCovered:"Voices available: English, Spanish, French, Italian, Portuguese.",
      voicePacksTitle:"Extra voices (download)", voicePacksIntro:"Languages Kokoro can't speak. Download a voice pack to hear replies aloud in them.",
      voicePackCa:"Catalan voice (Català)", voicePackDe:"German voice (Deutsch)", voicePackNl:"Dutch voice (Nederlands)",
      langNote:"Choose the language for the app. Your agent still replies in whatever language you write or speak.",
      emailNotConfigured:"Email isn't set up on this machine. Add your inbox settings in the environment to connect it.",
      emailInMemory:"{n} emails indexed on this device", emailNoneSynced:"Connected. No emails synced yet.",
      emailSync:"Sync now", emailSyncing:"Syncing… this can take a while.", emailSynced:"Synced · {n} new, {e} errors",
      emailDelete:"Delete synced emails", emailDeleteConfirm:"Delete all synced emails from your agent's memory?", emailDeleted:"Removed {n} emails",
      webEmpty:"No sites allowed yet. Add one to let your agent visit it.", webAddPh:"https://example.com",
      webAdd:"Add", webAddErr:"Use a full URL, like https://example.com", removeAria:"Remove",
      tasksEmpty:"No scheduled tasks yet.", taskName:"Name", taskGoal:"What should it do?", taskInterval:"Every — e.g. 30m, 2h, 1d",
      taskCreate:"Create task", taskCreateErr:"Couldn't create it. Check the interval (e.g. 30m, 2h, 1d).", taskFill:"Add a name, a goal and an interval.",
      taskPause:"Pause", taskResume:"Resume", taskOn:"on", taskPaused:"paused", taskDeleteConfirm:"Delete \"{name}\"?",
      modelName:"Agent name", modelTone:"Tone", modelMode:"Mode", modelLang:"Reply language", langAuto:"Auto (match my language)", modelModel:"Chat model", modelModelPh:"e.g. llama3.2:3b",
      modelDefault:"Default (this machine's model)",
      modelModelHint:"Pick a model you've installed. The first reply after switching is slower while it loads.",
      toneFormal:"Formal", toneNeutral:"Neutral", toneFriendly:"Friendly", modeConversational:"Conversational", modeProductive:"Productive",
      modelSave:"Save", modelSaving:"Saving…", modelSaved:"Saved ✓",
      secAgent:"Agent", advApply:"Apply", advApplied:"Applied ✓",
      modelPick:"Chat model", modelCurrentDefault:"(current default)", modelActiveTitle:"Active chat model",
      modelNone:"No models installed yet — download one below.", modelLoading:"Loading…",
      dlTitle:"Download a model", dlHint:"Models run entirely on your machine. Pick a recommended one, or type any Ollama model name.",
      mtUltralight:"Ultra-light", mtLight:"Light", mtBalanced:"Balanced", mtPowerful:"Powerful", mtCatalan:"Catalan", recBadge:"Best for your computer",
      recOnbA:"Your computer runs best with", recOnbB:"Download it?", recGet:"Download", recNo:"Not now",
      expBasic:"Vokter runs on your machine — replies will be modest, but private and free.", expCapable:"Your machine can run Vokter's sharper model for better replies.", expRunningBest:"You're running Vokter's sharper model — private and free.", expOk:"Got it",
      dlPh:"any Ollama model name, e.g. mistral", dlBtn:"Download", dlStop:"Stop", dlCancelled:"Download stopped.",
      dlManifest:"Preparing…", dlVerify:"Verifying…", dlDownloading:"Downloading", dlDone:"Downloaded ✓",
      dlErr:"Download failed", dlBusy:"A download is already running.", dlNameNeeded:"Type a model name first.",
      advTitle:"Advanced", advEngineToggle:"Use my own engine (advanced)",
      advEngineWarn:"An external engine sends your data outside Vokter's bundled, no-cloud engine — leave this off to keep everything on your machine.",
      advEnginePh:"http://127.0.0.1:11434", advEngineHint:"e.g. your system Ollama. The model list and downloads will target this engine.",
      advEngineBad:"Must be an http(s) URL, or empty for the bundled engine.",
      newChat:"New chat", theme:"Theme", themeAria:"Toggle light or dark theme", menu:"Menu", themeLight:"Light", themeDark:"Dark",
      chatsLabel:"Chats", noChats:"No conversations yet",
      convListError:"Couldn’t load your conversations — nothing has been deleted. Try again.",
      delConv:"Delete conversation",
      delConvConfirm:"Delete this conversation? Its messages are removed. Facts Vokter remembered (names, preferences) stay — manage them in Settings → Memory.",
      fgTitle:"Delete this conversation?",
      fgBase:"Its messages are removed. Facts Vokter remembered stay by default.",
      fgTick:"Also forget what Vokter learned only in this conversation:",
      fgKept:"Facts you also said in other conversations are kept.",
      fgNothing:"Nothing was learned only in this conversation — only its messages will be removed.",
      fgUnknown:"Couldn't check which facts were learned only here, so none will be forgotten — only the messages are removed.",
      fgMore:"…and {n} more",
      fgLess:"Show fewer",
      fgRestoreNote:"Before removing anything, Vokter saves a restore point to ~/vokter-backups/ — a small encrypted copy of just these facts, kept until you delete it (or 90 days). Manage it in Settings → Memory.",
      fgConfirm:"Delete",
      fgCancel:"Cancel",
      rpTitle:"Restore points",
      rpIntro:"Encrypted copies of facts you chose to forget — restore them if Vokter forgot too much. Kept until you delete them (or 90 days pass).",
      rpEmpty:"No restore points.",
      rpError:"Couldn't read restore points.",
      rpNFacts:"{n|fact|facts}",
      rpRestore:"Restore",
      rpRestoreAria:"Restore these facts",
      rpDelete:"Delete",
      rpDeleteAll:"Delete all",
      rpRestoredToast:"Restored {n|fact|facts}.",
      rpDeletedToast:"Restore point deleted.",
      rpDeleteConfirm:"Delete this restore point? The facts in it can no longer be recovered.",
      rpDeleteAllConfirm:"Delete every restore point? The facts in them can no longer be recovered.",
      tNow:"just now", tMin:"{n}m ago", tHour:"{n}h ago", tDay:"{n}d ago",
      lgnTitle:"Confirm sign-in", lgnVerifiedSite:"Verified site", lgnVerifiedNote:"Read from the browser after the page loaded — not what was typed or claimed.", lgnVerifiedNoteOauth:"You'll sign in on the provider's own page, in your browser — check the address bar there.", lgnSignInAs:"Sign in as", lgnProvider:"Sign-in provider", lgnScopes:"Access requested", lgnOauthReassure:"Revocable access — Vokter stores a token you can revoke anytime, never a password.", lgnPasswordNote:"Your saved password is typed directly into this site. Vokter never sees it, stores it, or sends it to the model.", lgnWrongSite:"Not the site you meant? Cancel — nothing is sent.", lgnConfirm:"Sign in", lgnCancel:"Cancel", lgnDone:"Signed in.", lgnFailed:"Sign-in didn't complete.", lgnUnavailable:"Sign-in is only available in the Vokter desktop app.", lgnModeOauth:"secure sign-in, no password stored", lgnModePassword:"password sign-in", lgnCmdHelp:"To sign in to a site, type `/login <site>` — e.g. `/login github`. You'll see exactly what you're authorizing before anything happens. Sites set up for sign-in:", lgnNoSites:"No sites are set up for sign-in yet.", lgnCmdDone:"Signed in to {site}.", lgnCmdCancelled:"Sign-in cancelled — nothing was sent.", lgnCmdUnknown:"No sign-in is set up for \"{site}\". Type `/login` to see available sites.", lgnCmdNotReady:"Sign-in isn't available on this install yet.", lgnCmdFailed:"Couldn't sign in to {site}.",
      payTitle:"Confirm payment", payVerifiedPayee:"Paying", payVerifiedNote:"You typed this address — check the domain is who you mean to pay.", payUnverifiableNote:"Destination not verifiable — you're trusting the agent's claim of who you're paying.", payAmount:"Amount", paySats:"{n} sats", payWalletNote:"Your own wallet opens to confirm and sign — Vokter never holds your funds or keys. Lightning payments are irreversible.", payWalletNoteCrypto:"Your own wallet opens to confirm and sign — Vokter never holds your funds or keys. Crypto payments are irreversible.", payConfirmBtn:"Open wallet to pay", payScanNote:"You'll scan this with your own wallet and confirm the destination there, on your device.", payHandoffTitle:"Scan to pay", payHandoffScan:"Scan this QR with your wallet, or", payOpenWallet:"Open in wallet", payHandoffDoneBtn:"Done", payHandoffNote:"Your wallet shows the real destination — confirm it there. Vokter never holds your funds or keys.", payCmdUsage:"To pay, type `/pay <lightning-address> <amount>` — e.g. `/pay alice@getalby.com 1000`.", payDone:"Opened your wallet to pay {domain}.", payCancelled:"Payment cancelled — nothing was sent.", payRejected:"Refused: the invoice didn't match the amount and payee you confirmed — nothing was sent.", payCeiling:"Refused: that would exceed a spending limit.", payNotReady:"Payment isn't available on this install yet.", payFailed:"Couldn't prepare the payment.", payUnavailable:"Payment is only available in the Vokter desktop app."
    },
    es:{
      onDevice:"En tu dispositivo", settings:"Ajustes", send:"Enviar", stopGen:"Detener generación", speak:"Hablar", addDoc:"Añadir un documento o imagen (lee el texto)",
      askImage:"Pregunta sobre una imagen", visionStaged:"Haz una pregunta sobre esta imagen…",
      visionDownload:"Descarga única para poder preguntar sobre imágenes", visionDownloading:"Descargando el modelo de visión",
      visionReady:"Modelo de visión listo — adjunta una imagen para preguntar.", visionDlFail:"No se pudo descargar el modelo de visión.",
      emptyTitle:"Hola. Soy tuyo.", emptyBody:"Aquí solo estáis tú y tu agente. Nada sale de esta máquina.",
      chipDoc:"Lee un documento conmigo", chipWhat:"¿Qué puedes hacer?", placeholder:"Escribe a tu agente…",
      listening:"Escuchando…", listeningBody:"Tómate tu tiempo. Te escucho solo en este dispositivo.", readAloud:"Leer en voz alta", stopAloud:"Parar", speaking:"Generando…",
      copyMsg:"Copiar", copied:"Copiado",
      reading:"Leyendo…", readDone:"Leído · {n|fragmento|fragmentos}, guardado en tu disco", readFail:"No pude leerlo",
      readingImg:"Leyendo el texto de la imagen…", readImgDone:"Texto leído · {n|fragmento|fragmentos}, guardado en tu disco",
      noReach:"No llego a tu agente. Asegúrate de que Vokter está funcionando en esta máquina e inténtalo de nuevo.",
      serverErr:"Algo ha ido mal.", noReachShort:"No llego a tu agente",
      replyInterrupted:"Respuesta interrumpida — incompleta",
      historyUnavailable:"No pude leer los mensajes anteriores de esta conversación — no se ha borrado nada.",
      wakingModel:"Despertando el modelo — la primera respuesta tarda más que las demás.",
      settingsNote:"Todo lo que hay aquí se queda en tu máquina. Tú controlas todo.",
      rowDocuments:"Documentos", rowEmail:"Correo", rowWeb:"Acceso a la web", rowTasks:"Tareas programadas",
      rowVoice:"Voz", rowModel:"Modelo y tono", rowSafety:"Reglas de Vokter", rowLanguage:"Idioma", soon:"Pronto",
      rowMemory:"Memoria",
      memIntro:"Lo que Vokter recuerda de ti. Todo vive en tu máquina — tú decides qué guarda.",
      memAlwaysOn:"Siempre presente", memAsNeeded:"Cuando haga falta", memAsNeededNote:"Se traen solo cuando son relevantes.",
      memBudget:"{used} de {limit} tokens", memBudgetNote:"Los datos «siempre presente» van en cada mensaje. Cuando se llena, Vokter mueve los más antiguos a «cuando haga falta» — no se borra nada. Los datos de salud y lo que fijes se quedan siempre.",
      memPin:"Mantener siempre", memUnpin:"Pasar a cuando haga falta", memProtected:"Protegido", memHealthNote:"Salud — siempre guardado",
      memEdit:"Editar", memEditSave:"Guardar", memEditCancel:"Cancelar",
      memAddPh:"Dile a Vokter algo para recordar…", memAdd:"Recordar",
      memMoved:"Moví {n} dato(s) antiguo(s) a «cuando haga falta» — siguen guardados y se usan cuando son relevantes.",
      memPinnedToast:"Guardado como siempre presente.", memUnpinnedToast:"Movido a cuando haga falta.", memSaved:"Guardado.", memDeletedToast:"Olvidado.",
      memDeleteConfirm:"¿Olvidar permanentemente «{fact}»?",
      memForgetAll:"Olvidar todo sobre mí", memForgetAllConfirm:"¿Olvidar permanentemente todo lo que Vokter sabe de ti?", memForgetAllConfirm2:"Esto borra los {n} dato(s) para siempre. ¿Continuar?", memForgotAll:"Olvidado todo ({n}).",
      memSearchPh:"Buscar en la memoria…", memEmpty:"Vokter aún no sabe nada de ti. Díselo en el chat («recuerda que…») o añade algo aquí.", memNoMatch:"Sin coincidencias.",
      memDesktopOnly:"Tu memoria solo está disponible en la app de escritorio de Vokter.",
      rowPeople:"Personas",
      peopleIntro:"Personas que Vokter ha conectado a partir de lo que le has contado. Enlaza hechos que NOMBRAN a alguien, y relaciones simples que puede leer directamente (como «hija» o «estudia en»). Todavía no conecta menciones con «ella/él» ni referencias implícitas.",
      peopleEmpty:"Vokter aún no ha conectado a nadie. Cuéntale sobre personas en el chat (p. ej. «mi hija Emma…») y aparecerán aquí.",
      peopleConnections:"Conexiones conocidas",
      peopleUnlinkAria:"Este dato no es sobre esta persona",
      peopleUnlinkConfirm:"¿Desvincular «{fact}» de {name}? El dato en sí se conserva.",
      peopleUnlinkedToast:"Desvinculado.",
      peopleMerge:"Combinar con…",
      peopleMergeConfirm:"¿Combinar {from} con {into}? Sus datos y conexiones se unen bajo {into}.",
      peopleMergedToast:"Combinado.",
      peopleDesktopOnly:"Las personas solo están disponibles en la app de escritorio de Vokter.",
      rowBackup:"Copia y recuperación",
      bkIntro:"Haz una copia de todo tu Vokter — memoria, identidad, todo — cifrada, en un archivo que guardas tú. Tú tienes la frase de recuperación; Vokter nunca la ve.",
      bkWarn:"Si pierdes esta frase Y tu ordenador, tu Vokter no se puede recuperar — nunca tenemos tu clave. Apúntala y guárdala bien.",
      bkSetupTitle:"1 · Configura tu frase de recuperación",
      bkWordsNote:"12 palabras (por defecto) o 24 — ambas totalmente seguras, 24 es solo más larga.",
      bkW12:"12 palabras", bkW24:"24 palabras",
      bkGenerate:"Crear frase de recuperación",
      bkPhraseTitle:"Apunta estas palabras, en orden, y guárdalas bien. Es la única forma de recuperar tu Vokter.",
      bkWrote:"La he apuntado y guardado de forma segura",
      bkFinish:"Terminar", bkReady:"✓ La recuperación está configurada.",
      bkExportTitle:"2 · Exporta una copia",
      bkExportNote:"Guárdala en tu propio USB o en una carpeta que sincronice tu nube (Drive/Dropbox/NAS) — Vokter nunca la sube, el proveedor solo ve texto cifrado.",
      bkExportPh:"Dónde guardar (p. ej. /home/tu/vokter-backup.db)",
      bkExport:"Exportar copia ahora", bkExported:"✓ Copia guardada — verificado que se descifra.",
      bkRestoreTitle:"Restaurar en un equipo nuevo",
      bkRestoreIntro:"¿Ordenador nuevo? Instala Vokter, elige tu archivo de copia e introduce tu frase.",
      bkRestorePathPh:"Ruta a tu archivo de copia", bkRestorePhrasePh:"Tus 12 o 24 palabras de recuperación",
      bkRestoreCheck:"Comprobar frase + copia", bkRestoreOk:"✓ Esta frase abre esta copia (del {date}).",
      bkRestoreNow:"Restaurar esta copia ahora", bkRestoreWarn:"Esto reemplaza todo lo de este Vokter con la copia y lo reinicia. Hazlo en una instalación nueva o vacía — no se puede deshacer.",
      bkRestoreConfirm:"¿Reemplazar este Vokter con la copia del {date}? Se sobrescribe todo lo que hay aquí. No se puede deshacer.",
      bkRestoring:"Restaurando… Vokter se reiniciará.", bkRestoreFail:"No se pudo iniciar la restauración — {msg}",
      bkSetupFirst:"Configura primero una frase de recuperación.", bkDesktopOnly:"La copia solo está disponible en la app de escritorio de Vokter.",
      docDeleteConfirm:"¿Borrar «{doc}» y todo lo que tu agente aprendió de él?", safetyBannerBad:"⚠ No se pudieron cargar las reglas de seguridad — toda acción protegida queda bloqueada o requiere confirmación hasta arreglarlo.",
      noteEmail:"Conecta un buzón — se indexa en esta máquina, nunca se sube.",
      noteWeb:"Elige a qué sitios puede acceder tu agente.",
      noteTasks:"Deja que tu agente trabaje con una rutina y te informe.",
      noteVoice:"Habla y escucha, todo en el dispositivo. Los controles completos llegarán a esta pantalla.",
      noteModel:"Elige cómo piensa y suena tu agente.",
      docsEmpty:"Aún no hay documentos. Adjunta uno desde el chat y tu agente lo leerá — todo en tu disco.",
      passages:"{n|fragmento|fragmentos}", deleted:"Borrado — el documento y su memoria", loading:"Cargando…",
      couldntCatch:"No te he entendido", micPerm:"Se necesita permiso del micrófono", voiceUnavail:"La voz no está disponible ahora mismo",
      dlVoice:"Obteniendo voz", dlStt:"Obteniendo modelo de voz", voiceNoLang:"Aún no hay voz local para este idioma", voiceNothing:"No hay nada que leer",
      voiceConvo:"Conversación por voz", vmPrepare:"Preparando…", vmThink:"Pensando…", vmThinkBody:"Preparando una respuesta.",
      vmSpeak:"Hablando…", vmSpeakBody:"Habla cuando quieras para interrumpir.", vmHeadphones:"Consejo: usa auriculares para un mejor resultado.",
      vmSlow:"La voz en directo puede ir lenta en este ordenador.", vmAutoNudge:"Elige un idioma en Ajustes para una voz más clara.",
      rowVoiceTts:"Voz (hablar)", rowVoiceStt:"Voz a texto (escuchar)", voiceNote:"La voz corre entera en tu máquina. Los modelos se descargan una vez desde los servidores de Vokter.",
      voiceReady:"Instalado ✓", voiceAbsent:"Sin descargar", voiceGet:"Descargar", voiceGetting:"Descargando…",
      voiceLangsCovered:"Voces disponibles: inglés, español, francés, italiano, portugués.",
      voicePacksTitle:"Voces adicionales (descargar)", voicePacksIntro:"Idiomas que Kokoro no habla. Descarga un paquete de voz para oír las respuestas en ellos.",
      voicePackCa:"Voz en catalán (Català)", voicePackDe:"Voz en alemán (Deutsch)", voicePackNl:"Voz en neerlandés (Nederlands)",
      langNote:"Elige el idioma de la app. Tu agente seguirá respondiendo en el idioma en que escribas o hables.",
      emailNotConfigured:"El correo no está configurado en esta máquina. Añade los datos de tu buzón en el entorno para conectarlo.",
      emailInMemory:"{n} correos indexados en este dispositivo", emailNoneSynced:"Conectado. Aún no hay correos sincronizados.",
      emailSync:"Sincronizar ahora", emailSyncing:"Sincronizando… puede tardar un poco.", emailSynced:"Sincronizado · {n} nuevos, {e} errores",
      emailDelete:"Borrar correos sincronizados", emailDeleteConfirm:"¿Borrar todos los correos sincronizados de la memoria de tu agente?", emailDeleted:"{n} correos eliminados",
      webEmpty:"Aún no hay sitios permitidos. Añade uno para que tu agente pueda visitarlo.", webAddPh:"https://ejemplo.com",
      webAdd:"Añadir", webAddErr:"Usa una URL completa, como https://ejemplo.com", removeAria:"Quitar",
      tasksEmpty:"Aún no hay tareas programadas.", taskName:"Nombre", taskGoal:"¿Qué debe hacer?", taskInterval:"Cada — p. ej. 30m, 2h, 1d",
      taskCreate:"Crear tarea", taskCreateErr:"No se pudo crear. Revisa el intervalo (p. ej. 30m, 2h, 1d).", taskFill:"Añade un nombre, un objetivo y un intervalo.",
      taskPause:"Pausar", taskResume:"Reanudar", taskOn:"activa", taskPaused:"en pausa", taskDeleteConfirm:"¿Borrar \"{name}\"?",
      modelName:"Nombre del agente", modelTone:"Tono", modelMode:"Modo", modelLang:"Idioma de respuesta", langAuto:"Auto (mi idioma)", modelModel:"Modelo de chat", modelModelPh:"p. ej. llama3.2:3b",
      modelDefault:"Por defecto (el modelo de esta máquina)",
      modelModelHint:"Elige un modelo que hayas instalado. La primera respuesta tras cambiar tarda más mientras se carga.",
      toneFormal:"Formal", toneNeutral:"Neutral", toneFriendly:"Cercano", modeConversational:"Conversacional", modeProductive:"Productivo",
      modelSave:"Guardar", modelSaving:"Guardando…", modelSaved:"Guardado ✓",
      secAgent:"Agente", advApply:"Aplicar", advApplied:"Aplicado ✓",
      modelPick:"Modelo de chat", modelCurrentDefault:"(por defecto actual)", modelActiveTitle:"Modelo de chat activo",
      modelNone:"Aún no hay modelos instalados — descarga uno abajo.", modelLoading:"Cargando…",
      dlTitle:"Descargar un modelo", dlHint:"Los modelos corren enteros en tu máquina. Elige uno recomendado o escribe cualquier nombre de modelo de Ollama.",
      mtUltralight:"Ultraligero", mtLight:"Ligero", mtBalanced:"Equilibrado", mtPowerful:"Potente", mtCatalan:"Catalán", recBadge:"Lo mejor para tu ordenador",
      recOnbA:"Tu ordenador funciona mejor con", recOnbB:"¿Lo descargas?", recGet:"Descargar", recNo:"Ahora no",
      expBasic:"Vokter funciona en tu equipo — las respuestas serán modestas, pero privadas y gratis.", expCapable:"Tu equipo puede ejecutar el modelo más potente de Vokter para respuestas mejores.", expRunningBest:"Estás usando el modelo más potente de Vokter — privado y gratis.", expOk:"Entendido",
      dlPh:"cualquier modelo de Ollama, p. ej. mistral", dlBtn:"Descargar", dlStop:"Parar", dlCancelled:"Descarga detenida.",
      dlManifest:"Preparando…", dlVerify:"Verificando…", dlDownloading:"Descargando", dlDone:"Descargado ✓",
      dlErr:"Falló la descarga", dlBusy:"Ya hay una descarga en curso.", dlNameNeeded:"Escribe primero un nombre de modelo.",
      advTitle:"Avanzado", advEngineToggle:"Usar mi propio motor (avanzado)",
      advEngineWarn:"Un motor externo saca tus datos del motor sin-nube empaquetado de Vokter — déjalo desactivado para mantener todo en tu máquina.",
      advEnginePh:"http://127.0.0.1:11434", advEngineHint:"p. ej. tu Ollama del sistema. La lista de modelos y las descargas apuntarán a este motor.",
      advEngineBad:"Debe ser una URL http(s), o vacío para el motor empaquetado.",
      newChat:"Nuevo chat", theme:"Tema", themeAria:"Cambiar tema claro u oscuro", menu:"Menú", themeLight:"Claro", themeDark:"Oscuro",
      chatsLabel:"Chats", noChats:"Aún no hay conversaciones",
      convListError:"No pude cargar tus conversaciones — no se ha borrado nada. Reinténtalo.",
      delConv:"Borrar conversación",
      delConvConfirm:"¿Borrar esta conversación? Se eliminan sus mensajes. Los datos que Vokter recordó (nombres, preferencias) se quedan — gestiónalos en Ajustes → Memoria.",
      fgTitle:"¿Borrar esta conversación?",
      fgBase:"Se eliminan sus mensajes. Los datos que Vokter recordó se quedan por defecto.",
      fgTick:"Olvidar también lo que Vokter aprendió solo en esta conversación:",
      fgKept:"Los datos que también dijiste en otras conversaciones se conservan.",
      fgNothing:"No se aprendió nada solo en esta conversación — solo se eliminarán sus mensajes.",
      fgUnknown:"No se pudo comprobar qué datos se aprendieron solo aquí, así que no se olvidará ninguno — solo se eliminan los mensajes.",
      fgMore:"…y {n} más",
      fgLess:"Mostrar menos",
      fgRestoreNote:"Antes de borrar nada, Vokter guarda un punto de restauración en ~/vokter-backups/ — una pequeña copia cifrada de solo estos datos, conservada hasta que la borres (o pasen 90 días). Gestiónalo en Ajustes → Memoria.",
      fgConfirm:"Borrar",
      fgCancel:"Cancelar",
      rpTitle:"Puntos de restauración",
      rpIntro:"Copias cifradas de los datos que elegiste olvidar — restáuralos si Vokter olvidó de más. Se conservan hasta que los borres (o pasen 90 días).",
      rpEmpty:"No hay puntos de restauración.",
      rpError:"No se pudieron leer los puntos de restauración.",
      rpNFacts:"{n|dato|datos}",
      rpRestore:"Restaurar",
      rpRestoreAria:"Restaurar estos datos",
      rpDelete:"Borrar",
      rpDeleteAll:"Borrar todo",
      rpRestoredToast:"Restaurado: {n|dato|datos}.",
      rpDeletedToast:"Punto de restauración borrado.",
      rpDeleteConfirm:"¿Borrar este punto de restauración? Los datos que contiene ya no se podrán recuperar.",
      rpDeleteAllConfirm:"¿Borrar todos los puntos de restauración? Los datos que contienen ya no se podrán recuperar.",
      tNow:"ahora", tMin:"hace {n}m", tHour:"hace {n}h", tDay:"hace {n}d",
      lgnTitle:"Confirmar inicio de sesión", lgnVerifiedSite:"Sitio verificado", lgnVerifiedNote:"Leído del navegador tras cargar la página — no lo que se escribió o se afirmó.", lgnVerifiedNoteOauth:"Iniciarás sesión en la página del proveedor, en tu navegador — comprueba la barra de direcciones allí.", lgnSignInAs:"Iniciar sesión como", lgnProvider:"Proveedor de acceso", lgnScopes:"Acceso solicitado", lgnOauthReassure:"Acceso revocable — Vokter guarda un token que puedes revocar cuando quieras, nunca una contraseña.", lgnPasswordNote:"Tu contraseña guardada se escribe directamente en este sitio. Vokter nunca la ve, ni la guarda, ni la envía al modelo.", lgnWrongSite:"¿No es el sitio que querías? Cancela — no se envía nada.", lgnConfirm:"Iniciar sesión", lgnCancel:"Cancelar", lgnDone:"Sesión iniciada.", lgnFailed:"No se pudo iniciar sesión.", lgnUnavailable:"El inicio de sesión solo está disponible en la app de escritorio de Vokter.", lgnModeOauth:"inicio seguro, sin guardar contraseña", lgnModePassword:"inicio con contraseña", lgnCmdHelp:"Para iniciar sesión en un sitio, escribe `/login <sitio>` — p. ej. `/login github`. Verás exactamente qué autorizas antes de que ocurra nada. Sitios configurados para iniciar sesión:", lgnNoSites:"Aún no hay sitios configurados para iniciar sesión.", lgnCmdDone:"Sesión iniciada en {site}.", lgnCmdCancelled:"Inicio de sesión cancelado — no se envió nada.", lgnCmdUnknown:"No hay inicio de sesión configurado para «{site}». Escribe `/login` para ver los sitios disponibles.", lgnCmdNotReady:"El inicio de sesión aún no está disponible en esta instalación.", lgnCmdFailed:"No se pudo iniciar sesión en {site}.",
      payTitle:"Confirmar pago", payVerifiedPayee:"Pagando a", payVerifiedNote:"Tú escribiste esta dirección — comprueba que el dominio es a quien quieres pagar.", payUnverifiableNote:"Destino no verificable — estás confiando en quién dice el agente que pagas.", payAmount:"Importe", paySats:"{n} sats", payWalletNote:"Se abre tu propia cartera para confirmar y firmar — Vokter nunca guarda tus fondos ni claves. Los pagos Lightning son irreversibles.", payConfirmBtn:"Abrir cartera para pagar", payScanNote:"Lo escanearás con tu propia cartera y confirmarás el destino allí, en tu dispositivo.", payHandoffTitle:"Escanea para pagar", payHandoffScan:"Escanea este QR con tu cartera, o", payOpenWallet:"Abrir en la cartera", payHandoffDoneBtn:"Hecho", payHandoffNote:"Tu cartera muestra el destino real — confírmalo allí. Vokter nunca guarda tus fondos ni claves.", payCmdUsage:"Para pagar, escribe `/pay <dirección-lightning> <importe>` — p. ej. `/pay alice@getalby.com 1000`.", payDone:"Abrí tu cartera para pagar a {domain}.", payCancelled:"Pago cancelado — no se envió nada.", payRejected:"Rechazado: la factura no coincidía con el importe y el destinatario que confirmaste — no se envió nada.", payCeiling:"Rechazado: superaría un límite de gasto.", payNotReady:"El pago aún no está disponible en esta instalación.", payFailed:"No se pudo preparar el pago.", payUnavailable:"El pago solo está disponible en la app de escritorio de Vokter.", payWalletNoteCrypto:"Se abre tu propia cartera para confirmar y firmar — Vokter nunca guarda tus fondos ni claves. Los pagos cripto son irreversibles."
    }
  };
  const LANGS=[{code:'en',name:'English'},{code:'es',name:'Español'}];
  // Durable UI prefs live in the encrypted DB (app/ui_prefs.py), injected into the page as
  // window.__vokterPrefs for a synchronous, flash-free first read (theme/lang apply at first
  // paint); writes go to PUT /api/prefs through the authed bridge. This replaces per-origin
  // localStorage, which was blank every launch — the backend binds a fresh port → new origin →
  // empty localStorage, so language/theme/dismissals reset each time (day-seven audit).
  const _prefs=(()=>{ try{ return Object.assign({}, window.__vokterPrefs||{}); }catch{ return {}; } })();
  function prefGet(key){ const v=_prefs[key]; return (v===undefined||v===null)?null:v; }
  function prefSet(key,value){ _prefs[key]=value; try{ vapi('/api/prefs',{method:'PUT',json:{prefs:{[key]:String(value)}}}); }catch{} }
  function loadLang(){ return prefGet('lang'); }
  function saveLang(l){ prefSet('lang',l); }
  let lang=(loadLang()||(navigator.language||'en').slice(0,2)); if(!T[lang]) lang='en';
  // {k} → the value; {k|one|many} → "N one" / "N many" by the value — plural grammar lives in the
  // STRING, picked here, so no call site ever renders "1 facts"/"1 datos" again (audit D8).
  function t(key,vars){ let s=(T[lang]&&T[lang][key])||T.en[key]||key;
    if(vars){ for(const k in vars){
      s=s.replace(new RegExp('\\{'+k+'\\|([^|}]*)\\|([^}]*)\\}','g'),(m,one,many)=>vars[k]+' '+(Number(vars[k])===1?one:many));
      s=s.replace('{'+k+'}',vars[k]); } }
    return s; }
  function applyStatic(){
    document.documentElement.lang=lang;
    document.querySelectorAll('[data-i18n]').forEach(el=>el.textContent=t(el.getAttribute('data-i18n')));
    document.querySelectorAll('[data-i18n-ph]').forEach(el=>el.setAttribute('placeholder',t(el.getAttribute('data-i18n-ph'))));
    document.querySelectorAll('[data-i18n-aria]').forEach(el=>el.setAttribute('aria-label',t(el.getAttribute('data-i18n-aria'))));
  }
  function setLang(l){ lang=l; saveLang(l); applyStatic(); renderHome(); refreshShell(); }

  let tT; function toast(m){const el=$('toast');el.textContent=m;el.classList.add('on');clearTimeout(tT);tT=setTimeout(()=>el.classList.remove('on'),2000);}

  // Authenticated API call for the human-gated mutating routes (settings/schedule/browse-allowlist).
  // Goes through the Electron bridge so the human-session token is attached in MAIN, never in page JS.
  // Returns a fetch-like {ok, status, json()}. Outside Electron (dev-in-browser, no bridge) it falls
  // back to a plain fetch with no token — the backend then 403s the gated routes, which is correct.
  // Read-only GETs are NOT gated and keep using plain fetch().
  async function vapi(path, opts){
    opts = opts || {};
    if(window.vokter && typeof window.vokter.api==='function'){
      const r = await window.vokter.api({path, method:opts.method||'GET', json:opts.json});
      return { ok: r.status>=200 && r.status<300, status: r.status, json: async()=>r.body };
    }
    const init = { method: opts.method||'GET', headers:{} };
    if(opts.json!==undefined){ init.headers['Content-Type']='application/json'; init.body=JSON.stringify(opts.json); }
    return fetch(path, init);
  }

  // ── Tier-3 web.login human-confirm sheet (step 6). The LAST gate before any sign-in: shows the
  //    RESOLVED origin (read from the browser, never the model's claim), which identity, and for
  //    OAuth the provider + requested scopes. Returns a Promise<boolean>. Pure UI — it NEVER sees
  //    or carries a secret; wiring this to the live web.login call (via the token bridge) lands only
  //    after review. CSP-safe: every dynamic field (origin/identity/provider/scopes) via textContent.
  function loginConfirm(details){
    // details = { origin, identity, mode:'oauth'|'password', provider?, scopes?:[] }
    return new Promise(resolve=>{
      const ov=document.createElement('div'); ov.className='lgn-ov'; ov.setAttribute('role','dialog'); ov.setAttribute('aria-modal','true');
      const card=document.createElement('div'); card.className='lgn-card'; ov.appendChild(card);

      const hd=document.createElement('div'); hd.className='lgn-hd';
      hd.innerHTML='<svg class="sh" viewBox="0 0 48 56" fill="none"><path d="M24 2.5 41.5 9.2V26.5C41.5 39.5 33.7 48.7 24 53.5 14.3 48.7 6.5 39.5 6.5 26.5V9.2Z" stroke-width="2.6" stroke-linejoin="round"/><circle cx="24" cy="27" r="4.2"/></svg>';
      const h3=document.createElement('h3'); h3.textContent=t('lgnTitle'); hd.appendChild(h3); card.appendChild(hd);

      // the RESOLVED origin — the anti-phishing anchor; biggest element, mono, lock glyph
      const slbl=document.createElement('div'); slbl.className='lgn-lbl'; slbl.textContent=t('lgnVerifiedSite'); card.appendChild(slbl);
      const site=document.createElement('div'); site.className='lgn-site';
      site.innerHTML='<svg width="15" height="15" viewBox="0 0 24 24" fill="none"><rect x="4" y="10" width="16" height="10" rx="2" fill="currentColor"/><path d="M8 10V7a4 4 0 018 0v3" stroke="currentColor" stroke-width="2"/></svg>';
      const u=document.createElement('span'); u.className='u'; u.textContent=details.origin; site.appendChild(u); card.appendChild(site);
      const vnote=document.createElement('div'); vnote.className='lgn-note'; vnote.textContent=t(details.mode==='oauth'?'lgnVerifiedNoteOauth':'lgnVerifiedNote'); card.appendChild(vnote);

      // which identity/account
      const idrow=document.createElement('div'); idrow.className='lgn-row';
      const idl=document.createElement('div'); idl.className='lgn-lbl'; idl.textContent=t('lgnSignInAs'); idrow.appendChild(idl);
      const idv=document.createElement('div'); idv.className='v mono'; idv.textContent=details.identity; idrow.appendChild(idv); card.appendChild(idrow);

      if(details.mode==='oauth'){
        if(details.provider){ const pr=document.createElement('div'); pr.className='lgn-row';
          const pl=document.createElement('div'); pl.className='lgn-lbl'; pl.textContent=t('lgnProvider'); pr.appendChild(pl);
          const pv=document.createElement('div'); pv.className='v'; pv.textContent=details.provider; pr.appendChild(pv); card.appendChild(pr); }
        if(details.scopes&&details.scopes.length){ const sr=document.createElement('div'); sr.className='lgn-row';
          const sl=document.createElement('div'); sl.className='lgn-lbl'; sl.textContent=t('lgnScopes'); sr.appendChild(sl);
          const ul=document.createElement('ul'); ul.className='lgn-scopes';
          details.scopes.forEach(s=>{ const li=document.createElement('li'); li.textContent=s; ul.appendChild(li); }); sr.appendChild(ul); card.appendChild(sr); }
        const re=document.createElement('div'); re.className='lgn-reassure'; re.textContent=t('lgnOauthReassure'); card.appendChild(re);
      } else {
        const pn=document.createElement('div'); pn.className='lgn-reassure'; pn.textContent=t('lgnPasswordNote'); card.appendChild(pn);
      }

      const wrong=document.createElement('div'); wrong.className='lgn-wrong'; wrong.textContent=t('lgnWrongSite'); card.appendChild(wrong);

      const acts=document.createElement('div'); acts.className='lgn-acts';
      const cancel=document.createElement('button'); cancel.className='lgn-cancel'; cancel.textContent=t('lgnCancel');
      const ok=document.createElement('button'); ok.className='lgn-confirm'; ok.textContent=t('lgnConfirm');
      acts.appendChild(cancel); acts.appendChild(ok); card.appendChild(acts);

      let done=false;
      function close(val){ if(done) return; done=true; document.removeEventListener('keydown',onKey); ov.remove(); resolve(val); }
      function onKey(e){ if(e.key==='Escape') close(false); }
      cancel.addEventListener('click',()=>close(false));
      ok.addEventListener('click',()=>close(true));
      ov.addEventListener('click',e=>{ if(e.target===ov) close(false); });   // backdrop = cancel
      document.addEventListener('keydown',onKey);
      document.body.appendChild(ov);
      cancel.focus();   // safe default: a stray Enter cancels, never auto-confirms a sign-in
    });
  }

  // Two-phase web.login driver — the ONLY initiator of a Tier-3 sign-in from the UI. Phase 1 asks the
  // backend to navigate read-only and return the RESOLVED origin; we show loginConfirm(); on approval,
  // phase 2 (confirm:true) tells the backend to inject. The password is never here — status only. The
  // call goes through the token bridge (window.vokter.webLogin); outside Electron there is no bridge, so
  // sign-in is simply unavailable (the human-session token never lives in page JS).
  function _lgnDetail(r){ try{ const d=r&&r.body&&r.body.detail; return (typeof d==='string'?d:'')||''; }catch{ return ''; } }
  async function startWebLogin(site, identity){
    if(!(window.vokter && window.vokter.webLogin)) return {status:'unavailable'};
    const p1=await window.vokter.webLogin({site, identity_ref:identity});
    if(p1.status===403) return {status:'blocked'};
    if(p1.status===404) return {status:'unknown_site'};
    if(p1.status===503) return {status:'not_ready', detail:_lgnDetail(p1)};
    if(p1.status!==428)  return {status:'error', detail:_lgnDetail(p1)};
    const d=(p1.body&&p1.body.detail)||{};
    const ok=await loginConfirm({origin:d.resolved_origin, identity:d.identity||identity, mode:d.mode||'password', provider:d.provider, scopes:d.scopes});
    if(!ok) return {status:'cancelled'};                                // human declined → nothing injected
    const p2=await window.vokter.webLogin({site, identity_ref:identity, confirm:true});
    if(p2.status===200 && p2.body && p2.body.status) return {status:p2.body.status};
    if(p2.status===503) return {status:'not_ready', detail:_lgnDetail(p2)};
    return {status:'failed', detail:_lgnDetail(p2)};
  }
  try{ window.__vokterStartWebLogin=startWebLogin; }catch{}   // programmatic entry; harmless (bridge-gated + CONFIRM-human-only)

  // The /login composer command — the USER-initiated sign-in affordance. Handled ENTIRELY in the
  // renderer: the agent/model never sees it and never drives a login (no model-in-the-loop, so a
  // prompt-injected model can't initiate one). The human types it, then the confirm sheet (resolved
  // origin + identity + provider/scopes) gates it. web.login stays CONFIRM-human-only + bridge-only.
  //   /login                    → list the sites a sign-in is wired for
  //   /login <site> [as <id>]   → start a sign-in (identity defaults to "me")
  async function handleLoginCommand(text){
    addUser(text);                                                 // echo the command as a user bubble
    const m=text.trim().match(/^\/login(?:\s+(\S+)(?:\s+as\s+(.+))?)?\s*$/i);
    const site=(m&&m[1]||'').trim(); const identity=((m&&m[2])||'me').trim();
    if(!site || site.toLowerCase()==='help'){
      let sites=[]; try{ const r=await fetch('/api/web/login/sites'); if(r.ok) sites=await r.json(); }catch{}
      const lines=(sites||[]).map(s=>`• \`${s.site}\`${s.provider?` — ${s.provider}`:''} (${s.mode==='oauth'?t('lgnModeOauth'):t('lgnModePassword')})`);
      addAgent(t('lgnCmdHelp')+(lines.length?('\n\n'+lines.join('\n')):('\n\n'+t('lgnNoSites')))); return;
    }
    const res=await startWebLogin(site, identity); const st=res&&res.status;
    if(st==='succeeded')        addAgent(t('lgnCmdDone',{site}));
    else if(st==='cancelled')   addAgent(t('lgnCmdCancelled'));
    else if(st==='unavailable') addAgent(t('lgnUnavailable'));
    else if(st==='unknown_site')addAgent(t('lgnCmdUnknown',{site}));
    else if(st==='not_ready')   addAgent(t('lgnCmdNotReady')+(res.detail?('\n\n'+res.detail):''));
    else                        addAgent(t('lgnCmdFailed',{site}));
  }

  // ── Tier-3 web.pay confirm sheet — per-payment, MANDATORY (crypto is irreversible). Shows the
  //    human-verifiable payee DOMAIN + amount; the user's OWN wallet does the signing. Returns a
  //    Promise<boolean>. Pure UI — no funds, no keys, no invoice ever here. Reuses the .lgn-* styles.
  function payConfirm(details){
    // details = { payee_domain, amount_sats, verifiable }
    return new Promise(resolve=>{
      const ov=document.createElement('div'); ov.className='lgn-ov'; ov.setAttribute('role','dialog'); ov.setAttribute('aria-modal','true');
      const card=document.createElement('div'); card.className='lgn-card'; ov.appendChild(card);
      const hd=document.createElement('div'); hd.className='lgn-hd';
      hd.innerHTML='<svg class="sh" viewBox="0 0 48 56" fill="none"><path d="M24 2.5 41.5 9.2V26.5C41.5 39.5 33.7 48.7 24 53.5 14.3 48.7 6.5 39.5 6.5 26.5V9.2Z" stroke-width="2.6" stroke-linejoin="round"/><circle cx="24" cy="27" r="4.2"/></svg>';
      const h3=document.createElement('h3'); h3.textContent=t('payTitle'); hd.appendChild(h3); card.appendChild(hd);
      const plbl=document.createElement('div'); plbl.className='lgn-lbl'; plbl.textContent=t('payVerifiedPayee'); card.appendChild(plbl);
      const site=document.createElement('div'); site.className='lgn-site';
      if(details.verifiable) site.innerHTML='<svg width="15" height="15" viewBox="0 0 24 24" fill="none"><rect x="4" y="10" width="16" height="10" rx="2" fill="currentColor"/><path d="M8 10V7a4 4 0 018 0v3" stroke="currentColor" stroke-width="2"/></svg>';
      const u=document.createElement('span'); u.className='u'; u.textContent=details.payee_domain; site.appendChild(u); card.appendChild(site);
      const vnote=document.createElement('div'); vnote.className='lgn-note'; vnote.textContent=t(details.verifiable?'payVerifiedNote':'payUnverifiableNote'); card.appendChild(vnote);
      const amr=document.createElement('div'); amr.className='lgn-row';
      const aml=document.createElement('div'); aml.className='lgn-lbl'; aml.textContent=t('payAmount'); amr.appendChild(aml);
      const amv=document.createElement('div'); amv.className='v mono'; amv.textContent=details.amountLabel||t('paySats',{n:details.amount_sats}); amr.appendChild(amv); card.appendChild(amr);
      const re=document.createElement('div'); re.className='lgn-reassure'; re.textContent=t(details.cryptoGeneric?'payWalletNoteCrypto':'payWalletNote'); card.appendChild(re);
      // The off-Vokter second check: the user's own wallet shows + confirms the destination independently.
      const sc=document.createElement('div'); sc.className='lgn-note'; sc.textContent=t('payScanNote'); card.appendChild(sc);
      const acts=document.createElement('div'); acts.className='lgn-acts';
      const cancel=document.createElement('button'); cancel.className='lgn-cancel'; cancel.textContent=t('lgnCancel');
      const ok=document.createElement('button'); ok.className='lgn-confirm'; ok.textContent=t('payConfirmBtn');
      acts.appendChild(cancel); acts.appendChild(ok); card.appendChild(acts);
      let done=false;
      function close(val){ if(done) return; done=true; document.removeEventListener('keydown',onKey); ov.remove(); resolve(val); }
      function onKey(e){ if(e.key==='Escape') close(false); }
      cancel.addEventListener('click',()=>close(false));
      ok.addEventListener('click',()=>close(true));
      ov.addEventListener('click',e=>{ if(e.target===ov) close(false); });
      document.addEventListener('keydown',onKey);
      document.body.appendChild(ov);
      cancel.focus();   // irreversible payment → a stray Enter cancels, never auto-pays
    });
  }

  // Two-phase web.pay driver (Lightning). Phase 1 resolves + integrity-checks + returns the payee domain +
  // amount; payConfirm() gates it; phase 2 returns the public lightning: request, which the renderer
  // presents as a QR + deep-link. Vokter stores nothing that can move money.
  async function startWebPay(payee, amount){
    if(!(window.vokter && window.vokter.webPay)) return {status:'unavailable'};
    const p1=await window.vokter.webPay({payee, amount_sats:amount});
    if(p1.status===403) return {status:'ceiling', detail:_lgnDetail(p1)};
    if(p1.status===422) return {status:'rejected', detail:_lgnDetail(p1)};
    if(p1.status===400) return {status:'bad_payee'};
    if(p1.status===503) return {status:'not_ready', detail:_lgnDetail(p1)};
    if(p1.status!==428)  return {status:'error', detail:_lgnDetail(p1)};
    const d=(p1.body&&p1.body.detail)||{};
    const ok=await payConfirm({payee_domain:d.payee_domain, amount_sats:d.amount_sats, verifiable:d.verifiable!==false});
    if(!ok) return {status:'cancelled'};
    const p2=await window.vokter.webPay({payee, amount_sats:amount, confirm:true});
    if(p2.status===200 && p2.body && p2.body.status==='ready'){
      await payHandoff({uri:p2.body.handoff_uri||'', destLabel:p2.body.payee_domain, amountLabel:t('paySats',{n:amount}), verifiable:true});
      return {status:'ready', domain:p2.body.payee_domain};
    }
    if(p2.status===422) return {status:'rejected', detail:_lgnDetail(p2)};
    if(p2.status===403) return {status:'ceiling', detail:_lgnDetail(p2)};
    if(p2.status===404) return {status:'no_connection'};
    return {status:'failed', detail:_lgnDetail(p2)};
  }
  try{ window.__vokterStartWebPay=startWebPay; }catch{}

  // Render an inert payment URI (lightning:/bitcoin:/ethereum:) as a scannable QR — the PRIMARY hand-off
  // for every crypto rail. Built via DOM (createElementNS) so it's CSP-clean (no innerHTML, no data: img);
  // qrcode-generator (vendored, MIT) is a thin encoder — the URI is the integrity artifact, the QR a
  // faithful transform of it. White quiet-zone + background so any wallet camera reads it.
  function renderQrSvg(uri, px){
    px=px||220; const NS='http://www.w3.org/2000/svg';
    const svg=document.createElementNS(NS,'svg'); svg.setAttribute('width',px); svg.setAttribute('height',px);
    svg.setAttribute('role','img'); svg.setAttribute('aria-label','Payment QR code'); svg.setAttribute('class','pay-qr');
    try{
      if(!window.qrcode) throw new Error('qr lib missing');
      const qr=window.qrcode(0,'M'); qr.addData(String(uri)); qr.make();
      const n=qr.getModuleCount(), margin=4, total=n+margin*2;
      svg.setAttribute('viewBox','0 0 '+total+' '+total);
      const bg=document.createElementNS(NS,'rect');
      bg.setAttribute('x','0'); bg.setAttribute('y','0'); bg.setAttribute('width',total); bg.setAttribute('height',total); bg.setAttribute('fill','#ffffff');
      svg.appendChild(bg);
      let d=''; for(let r=0;r<n;r++) for(let c=0;c<n;c++) if(qr.isDark(r,c)) d+='M'+(c+margin)+' '+(r+margin)+'h1v1h-1z';
      const path=document.createElementNS(NS,'path'); path.setAttribute('d',d); path.setAttribute('fill','#000000'); svg.appendChild(path);
    }catch(e){
      const txt=document.createElementNS(NS,'text'); txt.setAttribute('x','8'); txt.setAttribute('y','20'); txt.textContent='QR unavailable'; svg.appendChild(txt);
    }
    return svg;
  }

  // The POST-confirm hand-off sheet: the integrity-verified payment request as a QR + a clickable deep-link.
  // Shown only AFTER the human confirmed in payConfirm() and phase-2 passed integrity — so a substituted
  // address is rejected BEFORE any QR exists. The user pays from their OWN wallet (scan or tap); Vokter
  // opens no session and never gets signing authority.
  function payHandoff(details){
    return new Promise(resolve=>{
      const ov=document.createElement('div'); ov.className='lgn-ov'; ov.setAttribute('role','dialog'); ov.setAttribute('aria-modal','true');
      const card=document.createElement('div'); card.className='lgn-card'; ov.appendChild(card);
      const hd=document.createElement('div'); hd.className='lgn-hd';
      const h3=document.createElement('h3'); h3.textContent=t('payHandoffTitle'); hd.appendChild(h3); card.appendChild(hd);
      if(details.destLabel){ const pl=document.createElement('div'); pl.className='lgn-lbl'; pl.textContent=t('payVerifiedPayee'); card.appendChild(pl);
        const ds=document.createElement('div'); ds.className='lgn-site'; const u=document.createElement('span'); u.className='u mono'; u.textContent=details.destLabel; ds.appendChild(u); card.appendChild(ds); }
      if(details.verifiable===false){ const cav=document.createElement('div'); cav.className='lgn-note'; cav.textContent=t('payUnverifiableNote'); card.appendChild(cav); }
      if(details.amountLabel){ const ar=document.createElement('div'); ar.className='lgn-row';
        const al=document.createElement('div'); al.className='lgn-lbl'; al.textContent=t('payAmount'); ar.appendChild(al);
        const av=document.createElement('div'); av.className='v mono'; av.textContent=details.amountLabel; ar.appendChild(av); card.appendChild(ar); }
      const qrw=document.createElement('div'); qrw.className='pay-qr-wrap'; qrw.appendChild(renderQrSvg(details.uri)); card.appendChild(qrw);
      const scan=document.createElement('div'); scan.className='lgn-note'; scan.textContent=t('payHandoffScan'); card.appendChild(scan);
      const acts=document.createElement('div'); acts.className='lgn-acts';
      const open=document.createElement('button'); open.className='lgn-cancel'; open.textContent=t('payOpenWallet');
      const done=document.createElement('button'); done.className='lgn-confirm'; done.textContent=t('payHandoffDoneBtn');
      acts.appendChild(open); acts.appendChild(done); card.appendChild(acts);
      const note=document.createElement('div'); note.className='lgn-reassure'; note.textContent=t('payHandoffNote'); card.appendChild(note);
      let closed=false;
      function close(){ if(closed) return; closed=true; document.removeEventListener('keydown',onKey); ov.remove(); resolve(true); }
      function onKey(e){ if(e.key==='Escape') close(); }
      open.addEventListener('click',()=>{ try{ if(window.vokter&&window.vokter.openPayUri) window.vokter.openPayUri(details.uri); }catch{} });
      done.addEventListener('click',close);
      ov.addEventListener('click',e=>{ if(e.target===ov) close(); });
      document.addEventListener('keydown',onKey);
      document.body.appendChild(ov); done.focus();
    });
  }
  try{ window.__vokterPayHandoff=payHandoff; }catch{}

  // Two-phase driver for the opaque-crypto rail (x402 + direct on-chain). Phase 1 resolves + returns the
  // sheet fields (verifiable:false + caveat for an opaque address); payConfirm() gates it; phase 2 is
  // integrity-checked (MAIN replays the confirmed fields + token — the page sends no address), then the
  // QR hand-off is presented. The confirm-token lives in MAIN and never reaches here.
  async function startWebPayOnchain(req){
    if(!(window.vokter && window.vokter.webPayOnchain)) return {status:'unavailable'};
    const p1=await window.vokter.webPayOnchain({rail:req.rail, asset:req.asset, network:req.network, destination:req.destination, amount:req.amount, challenge:req.challenge||null});
    if(p1.status===403) return {status:'ceiling'};
    if(p1.status===422) return {status:'rejected'};
    if(p1.status===400) return {status:'error'};
    if(p1.status===503) return {status:'not_ready'};
    if(p1.status!==428)  return {status:'error'};
    const d=p1.body||{};
    const amountLabel=(d.amount||req.amount)+' '+(d.asset||req.asset||'');
    const ok=await payConfirm({payee_domain:d.destination||req.destination, amountLabel, verifiable:d.verifiable===true, via:'handoff', cryptoGeneric:true});
    if(!ok) return {status:'cancelled'};
    const p2=await window.vokter.webPayOnchain({confirm:true});
    if(p2.status===200 && p2.body && p2.body.status==='ready'){
      const h=p2.body.handoff||{}; const uri=(h&&h.uri)||'';
      await payHandoff({uri, destLabel:p2.body.destination, amountLabel:(p2.body.amount)+' '+(p2.body.asset||''), verifiable:p2.body.verifiable===true});
      return {status:'ready'};
    }
    if(p2.status===422) return {status:'rejected'};
    if(p2.status===403) return {status:'ceiling'};
    return {status:'failed'};
  }
  try{ window.__vokterStartWebPayOnchain=startWebPayOnchain; }catch{}

  // The /pay composer command — user-initiated, model-out-of-the-loop (same discipline as /login).
  //   /pay <lightning-address> <amount>   (amount in sats)
  async function handlePayCommand(text){
    addUser(text);
    const m=text.trim().match(/^\/pay\s+(\S+)\s+([\d.,]+)(?:\s*sats?)?\s*$/i);
    const amount=m?parseInt(m[2].replace(/[.,]/g,''),10):0;
    if(!m || !amount || amount<=0){ addAgent(t('payCmdUsage')); return; }
    const res=await startWebPay(m[1].trim(), amount); const st=res&&res.status;
    // Surface the backend's SPECIFIC reason (which field failed: amount vs description_hash vs
    // description, or which ceiling) under the human-readable line — so a refusal is diagnosable in
    // chat, not only in the terminal. res.detail is the 422/403 detail string (never a secret).
    const why=(res&&typeof res.detail==='string'&&res.detail)?('\n\n'+res.detail):'';
    if(st==='ready')            addAgent(t('payDone',{domain:res.domain||m[1].trim()}));
    else if(st==='cancelled')   addAgent(t('payCancelled'));
    else if(st==='unavailable') addAgent(t('payUnavailable'));
    else if(st==='rejected')    addAgent(t('payRejected')+why);
    else if(st==='ceiling')     addAgent(t('payCeiling')+why);
    else if(st==='bad_payee')   addAgent(t('payCmdUsage'));
    else if(st==='not_ready')   addAgent(t('payNotReady')+why);
    else                        addAgent(t('payFailed')+why);
  }

  // Dev-preview ONLY (xvfb, never :0): ?__loginpreview=oauth|password renders the sheet with MOCK
  // data so the UX can be screenshotted before web.login is wired live. No-op in normal use.
  function _lgnPreview(){ try{
    const p=new URLSearchParams(location.search); const m=p.get('__loginpreview'); if(!m) return;
    const L=p.get('__lang'); if(L&&T[L]) lang=L;                                   // preview-only lang override
    const TH=p.get('__theme'); if(TH==='dark'||TH==='light') document.documentElement.setAttribute('data-theme',TH);
    if(m==='oauth') loginConfirm({origin:'https://accounts.google.com', identity:'you@example.com', mode:'oauth', provider:'Google', scopes:['View your email address','Read your calendar (read-only)','Send email on your behalf']});
    else if(m==='password') loginConfirm({origin:'https://login.example.com', identity:'you@example.com', mode:'password'});
    else if(m==='cmd') handleLoginCommand('/login');   // the /login help listing in the chat (needs backend)
    else if(m==='pay') payConfirm({payee_domain:'getalby.com', amount_sats:1000, verifiable:true});
    // QR hand-off previews (xvfb-only): the post-confirm sheet for an opaque on-chain address + a Lightning uri.
    else if(m==='payqr') payHandoff({uri:'ethereum:0x833589fcd6edb6e08f4c7c32d4f71b54bda02913@8453/transfer?address=0x1111111111111111111111111111111111111111&uint256=1000000', destLabel:'0x1111…1111', amountLabel:'1000000 (USDC, Base)', verifiable:false});
    else if(m==='payqrln') payHandoff({uri:'lightning:lnbc10u1p3pj257pp5qqqsyqcyq5rqwzqfqqqsyqcyq5rqwzqfqqqsyqcyq5rqwzqfqypqdq', destLabel:'getalby.com', amountLabel:'1000 sats', verifiable:true});
    else if(m==='payconfirmoc') payConfirm({payee_domain:'0x1111…1111', amountLabel:'1000000 (USDC, Base)', verifiable:false, via:'handoff', cryptoGeneric:true});
  }catch{} }
  if(document.readyState==='loading') addEventListener('DOMContentLoaded',_lgnPreview); else _lgnPreview();

  // ── Markdown for the agent's replies. Escape-first + a strict link-scheme allowlist,
  //    so no raw HTML from the model/RAG ever reaches the DOM (only <strong>/<em>/<a>/
  //    <code>/<pre>/lists/quotes we emit ourselves). User messages stay plain textContent.
  function _esc(s){ return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
  function _safeHref(url){ const u=String(url).trim().replace(/[\u0000-\u0020]/g,''); return /^(https?:|mailto:)/i.test(u)?u:null; }
  function _inline(t){
    const codes=[];
    t=t.replace(/`([^`]+)`/g,(m,c)=>{ codes.push('<code class="md-ic">'+_esc(c)+'</code>'); return '@@C'+(codes.length-1)+'@@'; });
    t=_esc(t);
    t=t.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,(m,txt,url)=>{ const h=_safeHref(url); return h?'<a href="'+_esc(h)+'" target="_blank" rel="noopener noreferrer">'+txt+'</a>':txt; });
    t=t.replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>').replace(/__([^_]+)__/g,'<strong>$1</strong>');
    t=t.replace(/(^|[^*])\*(?!\s)([^*\n]+?)\*/g,'$1<em>$2</em>').replace(/(^|[^\w_])_(?!\s)([^_\n]+?)_/g,'$1<em>$2</em>');
    return t.replace(/@@C(\d+)@@/g,(m,k)=>codes[+k]);
  }
  function mdToHtml(src){
    src=String(src).replace(/\r\n?/g,'\n');
    const blocks=[];
    src=src.replace(/```([^\n`]*)\n([\s\S]*?)```/g,(m,info,code)=>{
      const lang=(String(info).trim().match(/^[\w+.-]+/)||[''])[0], cls=lang?' class="lang-'+_esc(lang)+'"':'';
      blocks.push('<pre class="md-pre"><code'+cls+'>'+_esc(code.replace(/\n$/,''))+'</code></pre>');
      return '\n@@B'+(blocks.length-1)+'@@\n';
    });
    const lines=src.split('\n'), out=[]; let i=0, para=[];
    const flushP=()=>{ if(para.length){ out.push('<p>'+_inline(para.join('\n')).replace(/\n/g,'<br>')+'</p>'); para=[]; } };
    while(i<lines.length){
      const ln=lines[i], mb=ln.match(/^@@B(\d+)@@$/);
      if(mb){ flushP(); out.push(blocks[+mb[1]]); i++; continue; }
      if(/^\s*$/.test(ln)){ flushP(); i++; continue; }
      const mh=ln.match(/^(#{1,6})\s+(.*)$/);
      if(mh){ flushP(); const n=mh[1].length; out.push('<h'+n+' class="md-h">'+_inline(mh[2].trim())+'</h'+n+'>'); i++; continue; }
      if(/^\s*>\s?/.test(ln)){ flushP(); const qq=[]; while(i<lines.length&&/^\s*>\s?/.test(lines[i])){ qq.push(lines[i].replace(/^\s*>\s?/,'')); i++; } out.push('<blockquote class="md-bq">'+_inline(qq.join('\n')).replace(/\n/g,'<br>')+'</blockquote>'); continue; }
      if(/^\s*[-*+]\s+/.test(ln)){ flushP(); const it=[]; while(i<lines.length&&/^\s*[-*+]\s+/.test(lines[i])){ it.push('<li>'+_inline(lines[i].replace(/^\s*[-*+]\s+/,''))+'</li>'); i++; } out.push('<ul class="md-ul">'+it.join('')+'</ul>'); continue; }
      if(/^\s*\d+\.\s+/.test(ln)){ flushP(); const it=[]; while(i<lines.length&&/^\s*\d+\.\s+/.test(lines[i])){ it.push('<li>'+_inline(lines[i].replace(/^\s*\d+\.\s+/,''))+'</li>'); i++; } out.push('<ol class="md-ol">'+it.join('')+'</ol>'); continue; }
      para.push(ln); i++;
    }
    flushP();
    return out.join('');
  }
  const SHIELD='<svg viewBox="0 0 48 56" fill="none"><path d="M24 2.5 41.5 9.2V26.5C41.5 39.5 33.7 48.7 24 53.5 14.3 48.7 6.5 39.5 6.5 26.5V9.2Z" fill="none" stroke="#2D6A4F" stroke-width="2.6" stroke-linejoin="round"/><circle cx="24" cy="27" r="4.2" fill="#2D6A4F"/></svg>';

  const thread=$('thread'), empty=$('empty'), msgs=$('msgs'), q=$('q');
  let conversationId=null;
  function activate(){ if(empty.style.display!=='none'){empty.style.display='none';msgs.style.display='flex';} }
  function scroll(){ thread.scrollTop=thread.scrollHeight; }
  function addUser(text){ activate(); const d=document.createElement('div');d.className='b me';d.textContent=text;msgs.appendChild(d);scroll();return d; }
  function addFile(name){
    activate();
    const d=document.createElement('div');d.className='b file';
    d.innerHTML='<svg width="16" height="18" viewBox="0 0 24 24" fill="none"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" stroke="#2D6A4F" stroke-width="1.8" stroke-linejoin="round"/><path d="M14 2v6h6" stroke="#2D6A4F" stroke-width="1.8" stroke-linejoin="round"/></svg><div><div class="fn"></div><div class="fs"></div></div>';
    d.querySelector('.fn').textContent=name; d.querySelector('.fs').textContent=t('reading');
    msgs.appendChild(d);scroll();return d;
  }
  // Append the source chips + the read-aloud button to a finished agent bubble.
  // Shared by the one-shot addAgent and the streaming finalize so both look identical.
  function decorateAgent(mc,text,sources){
    if(sources&&sources.length){
      const s=document.createElement('div');s.className='sources';
      sources.slice(0,4).forEach(src=>{const c=document.createElement('span');c.className='src';c.textContent=(typeof src==='string')?src:(src.doc||src.source||'source');s.appendChild(c);});
      mc.appendChild(s);
    }
    const say=document.createElement('button');say.className='say';
    say.innerHTML='<svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M11 5 6 9H3v6h3l5 4V5z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M16 9a3.5 3.5 0 0 1 0 6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg><span>'+t('readAloud')+'</span>';
    say.onclick=()=>speak(text,say);
    mc.appendChild(say);
    // Copy — the audit's missing table stake: the only per-message control was Read aloud.
    // Copies the reply's plain text; clipboard API with an execCommand fallback (no permission UI).
    const cp=document.createElement('button');cp.className='say copy';
    cp.innerHTML='<svg width="13" height="13" viewBox="0 0 24 24" fill="none"><rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.7"/><path d="M5 15H4a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 4 3h9A1.5 1.5 0 0 1 14.5 4.5V5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg><span>'+t('copyMsg')+'</span>';
    cp.onclick=()=>{
      const ok=()=>toast(t('copied'));
      const fb=()=>{ try{ const ta=document.createElement('textarea'); ta.value=text; ta.style.position='fixed'; ta.style.opacity='0';
                     document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove(); ok(); }catch{} };
      if(navigator.clipboard&&navigator.clipboard.writeText){ navigator.clipboard.writeText(text).then(ok).catch(fb); } else fb();
    };
    mc.appendChild(cp);
  }
  // Truncation sentinel (⟦ … ⟧ at the END of an assistant turn) — the backend's mark, added at PERSIST
  // time, for a reply that did not finish (Stop or engine error). The renderer turns it into a styled
  // line instead of showing raw glyphs, so a stopped turn looks the SAME live and after a reload.
  // STRIP RULE (must match app/chat.py): anchor on the GLYPHS at the END only — never the localized
  // inner text, never mid-string (a user can paste ⟦ ⟧ and have it quoted back; that isn't a mark).
  const TRUNC_OPEN='⟦', TRUNC_CLOSE='⟧';
  function splitTruncation(text){
    const s=String(text==null?'':text), trimmed=s.replace(/\s+$/,'');
    if(trimmed.endsWith(TRUNC_CLOSE)){
      const o=trimmed.lastIndexOf(TRUNC_OPEN);
      if(o!==-1 && trimmed.indexOf(TRUNC_CLOSE,o)===trimmed.length-1)
        return {body:trimmed.slice(0,o).replace(/\s+$/,''), truncated:true};
    }
    return {body:s, truncated:false};
  }
  // Styled "reply interrupted" line (muted divider), from an i18n string — never the raw glyphs.
  function appendTruncLine(mc){
    const d=document.createElement('div');d.className='trunc';d.textContent=t('replyInterrupted');mc.appendChild(d);
  }
  // The oracle-safe history-unavailable signal (SPEC §4). Makes the backend's `history_withheld` flag
  // VISIBLE: a muted system line so an empty-when-it-shouldn't-be conversation never looks like normal
  // behaviour. CSP-safe (textContent). Only the authenticated human session ever receives the flag.
  function addSysNote(text){
    activate(); const d=document.createElement('div'); d.className='sysnote'; d.textContent=text;
    msgs.appendChild(d); scroll();
  }
  function addAgent(text,sources){
    activate();
    const d=document.createElement('div');d.className='b them';
    const av=document.createElement('span');av.className='av';av.innerHTML=SHIELD;
    const mc=document.createElement('div');mc.className='mc';
    const sp=splitTruncation(text);                              // stored turns may carry the sentinel
    const p=document.createElement('div');p.className='md';p.innerHTML=mdToHtml(sp.body);mc.appendChild(p);
    if(sp.truncated) appendTruncLine(mc);
    decorateAgent(mc,sp.body,sources);
    d.appendChild(av);d.appendChild(mc);
    msgs.appendChild(d);scroll();return d;
  }
  // A progressively-built agent bubble for streaming: the shield + an empty markdown
  // body appear first, update() re-renders the accumulated text as tokens land, and
  // finalize() paints the authoritative full answer once and adds sources + voice.
  function addAgentStreaming(){
    activate();
    const d=document.createElement('div');d.className='b them';
    const av=document.createElement('span');av.className='av';av.innerHTML=SHIELD;
    const mc=document.createElement('div');mc.className='mc';
    const p=document.createElement('div');p.className='md';mc.appendChild(p);
    d.appendChild(av);d.appendChild(mc);
    msgs.appendChild(d);scroll();
    return {
      update(raw){ p.innerHTML=mdToHtml(raw); scroll(); },
      // `truncated` = caller knows the stream was cut off (the streamed partial carries NO sentinel,
      // so Stop passes it explicitly); content ending in the sentinel (a reload) is detected too.
      finalize(text,sources,truncated){
        const sp=splitTruncation(text);
        p.innerHTML=mdToHtml(sp.body);
        if(sp.truncated||truncated) appendTruncLine(mc);
        decorateAgent(mc,sp.body,sources);
        scroll();
      },
    };
  }
  function addThinking(note){ activate(); const d=document.createElement('div');d.className='b them thinking';const av=document.createElement('span');av.className='av';av.innerHTML=SHIELD;const mc=document.createElement('div');mc.className='mc';mc.innerHTML='<span class="typing"><i></i><i></i><i></i></span>';if(note){const nn=document.createElement('div');nn.className='thinking-note';nn.textContent=note;mc.appendChild(nn);}d.appendChild(av);d.appendChild(mc);msgs.appendChild(d);scroll();return d; }

  // Route /api/ask through the Electron bridge (window.vokter.ask) when present: main
  // attaches the human-session token so it never lives in page JS — that token is what lets
  // the backend inject personal memory into the reply. Fall back to a direct fetch in a plain
  // browser / Docker (no token → memory withheld, deny-by-default). Returns a Response-like
  // {ok, status, json()} either way, so the handling below is identical for both paths.
  async function askBackend(payload,signal){
    if(window.vokter && window.vokter.ask){
      const {status, body}=await window.vokter.ask(payload);
      return { ok: status>=200 && status<300, status, json: async()=>{ if(body==null) throw new Error('empty body'); return body; } };
    }
    return fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal});
  }
  // While a reply is generating, the send (→) button becomes a Stop (square) that aborts the
  // in-flight /api/ask stream (same abort pattern as read-aloud). The already-streamed text
  // stays; the backend discards the partial turn. The input is disabled meanwhile, re-enabled
  // when the stream ends or is stopped.
  // Explicit icons (not a captured innerHTML — that proved fragile and could restore empty):
  const _SEND_ARROW='<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M4 12h15M13 6l6 6-6 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const _SEND_STOP='<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>';
  // _firstGen: the FIRST generation of this launch pays the one-time cold model load. This heuristic
  // is renderer-lifetime, which is correct ONLY while a renderer re-execution implies a cold backend:
  // today it does (single window; window-all-closed → app.quit; the only reload is the start-fresh
  // respawn, which restarts the backend → genuinely cold). The day a second surface or a global
  // Spotlight-style window can be torn down and recreated OVER A LIVE BACKEND, the model is warm and
  // this flag lies — at that point move "is the model cold?" onto backend model state (e.g. an
  // orchestrator/`/api/models` loaded signal), not the renderer's lifetime.
  let streaming=false, _askAborted=false, _askCtrl=null, _firstGen=true;
  function setBusy(b){
    streaming=b; const sb=$('sendBtn');
    q.disabled=b;                        // input disabled while generating…
    sb.disabled=false;                   // …but the button stays clickable so it can Stop
    sb.classList.toggle('stopping',b);
    sb.setAttribute('aria-label',t(b?'stopGen':'send'));
    sb.innerHTML = b ? _SEND_STOP : _SEND_ARROW;   // always a known icon — never blank
  }
  function stopStream(){                  // the Stop button while streaming
    _askAborted=true;
    if(window.vokter && window.vokter.askAbort) window.vokter.askAbort();   // Electron: main destroys the request
    if(_askCtrl){ try{ _askCtrl.abort(); }catch{} }                        // browser fallback: abort the fetch
  }
  async function send(){
    if(streaming) return;                       // in-flight guard: one generation at a time
    const text=q.value.trim();
    const img=_askImage;                        // Phase 2: a staged image to ask about (or null)
    if(!text && !img) return;                   // nothing to send
    // /login, /pay — user-initiated Tier-3 actions, handled in the renderer; the agent never sees them.
    if(text && /^\/login\b/i.test(text)){ q.value=''; await handleLoginCommand(text); return; }
    if(text && /^\/pay\b/i.test(text)){ q.value=''; await handlePayCommand(text); return; }
    addUser(text || ('🖼️ '+t('askImage'))); q.value=''; autogrowQ();   // collapse the grown box
    if(img) clearVisionStage();                 // consume the staged image for THIS turn only
    // The FIRST generation of this launch pays the one-time cold model load; show context on the
    // thinking bubble instead of bare dots. Flip once, HERE (not after the reply), so a first
    // generation that then errors doesn't re-arm the notice on the next message.
    const _wakeNote = _firstGen ? t('wakingModel') : null; _firstGen=false;

    // Streaming path — the Electron shell (window.vokter.askStream). Tokens arrive over
    // the onAskToken channel and paint live; the promise resolves with the authoritative
    // full answer + sources for the final render. main.js attaches the human-session
    // token to this request exactly like vokter:ask, so personal memory still injects.
    if(window.vokter && window.vokter.askStream && window.vokter.onAskToken){
      setBusy(true); _askAborted=false;
      const think=addThinking(_wakeNote);
      let view=null, raw='', raf=0;
      const paint=()=>{ if(raf) return; raf=requestAnimationFrame(()=>{ raf=0; if(view) view.update(raw); }); };
      const ensureBubble=()=>{ if(view===null){ think.remove(); view=addAgentStreaming(); } };
      const unsub=window.vokter.onAskToken(d=>{ ensureBubble(); raw+=(d&&d.text)||''; paint(); });
      const settle=(ok,body)=>{
        if(_askAborted){                             // Stop clicked: keep what streamed (marked interrupted,
          if(view){ view.finalize(raw,[],true); } else { think.remove(); }   // matching the persisted turn); drop the empty bubble if nothing streamed
        } else if(ok&&body){
          conversationId=body.conversation_id; ensureBubble();
          view.finalize(body.answer, body.sources);  // authoritative re-render (fixes any partial markdown)
          if(body.history_withheld) addSysNote(t('historyUnavailable'));
          refreshChats();   // a new/continued conversation appears (or moves up) in the list
        } else if(view){ view.finalize(raw||t('serverErr'), []); }
        else { think.remove(); addAgent(t('serverErr')); }
      };
      try{
        const {status,body}=await window.vokter.askStream({question:text,conversation_id:conversationId,image:img||undefined});
        unsub(); if(raf) cancelAnimationFrame(raf);
        settle(status>=200&&status<300, body);
      }catch{
        unsub(); if(raf) cancelAnimationFrame(raf);
        if(_askAborted){ if(view){ view.finalize(raw,[],true); } else { think.remove(); } }
        else if(view){ view.finalize(raw||t('noReach'), []); } else { think.remove(); addAgent(t('noReach')); }
      }finally{ setBusy(false); }
      return;
    }

    // Fallback — plain browser / no shell: non-streaming, but still abortable via the Stop button.
    setBusy(true); _askAborted=false; _askCtrl=new AbortController();
    const think=addThinking(_wakeNote);
    try{
      const r=await askBackend({question:text,conversation_id:conversationId,image:img||undefined}, _askCtrl.signal);
      let j; try{j=await r.json();}catch{ think.remove(); if(!_askAborted) addAgent(t('serverErr')); return; }
      think.remove();
      if(r.ok){ conversationId=j.conversation_id; addAgent(j.answer,j.sources); if(j.history_withheld) addSysNote(t('historyUnavailable')); }
      else{ addAgent(j.detail||t('serverErr')); }
    }catch(e){ think.remove(); if(!(_askAborted||(e&&e.name==='AbortError'))) addAgent(t('noReach')); }
    finally{ _askCtrl=null; setBusy(false); }
  }
  $('sendBtn').onclick=()=>{ if(streaming) stopStream(); else send(); };
  // Multiline composer: Enter sends, Shift+Enter inserts a newline (the day-seven audit's biggest
  // daily gap — the old input[type=text] collapsed a pasted paragraph to one line and every Enter sent).
  q.addEventListener('keydown',e=>{ if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send();} });
  // Auto-grow with content, cap at ~8 lines (then scroll) so a huge paste never swallows the thread.
  const _Q_MAX=168;
  function autogrowQ(){ q.style.height='auto'; q.style.height=Math.min(q.scrollHeight,_Q_MAX)+'px'; }
  q.addEventListener('input',autogrowQ);

  $('attachBtn').onclick=()=>$('fileInput').click();
  $('chipDoc').onclick=()=>$('fileInput').click();
  $('chipWhat').onclick=()=>{ q.value=t('chipWhat'); send(); };
  // Shared upload path for picker, clipboard paste, and drag-drop. Images go through the
  // same /api/docs endpoint — the backend OCRs them (reads text; it does NOT "understand"
  // the photo) and feeds the text into the normal chunk/embed/RAG pipeline.
  const _IMG_RE=/\.(png|jpe?g|webp|bmp|tiff?|gif)$/i;
  async function uploadFile(f){
    if(!f) return;
    const isImg = (f.type && f.type.startsWith('image/')) || _IMG_RE.test(f.name||'');
    const name = f.name || (isImg ? 'pasted-image.png' : 'file');
    const bubble=addFile(name); const fs=bubble.querySelector('.fs');
    if(isImg) fs.textContent=t('readingImg');
    const fd=new FormData(); fd.append('file', f, name);
    try{
      const r=await fetch('/api/docs',{method:'POST',body:fd}); const j=await r.json();
      fs.textContent = r.ok ? t(isImg?'readImgDone':'readDone',{n:j.chunks}) : t('readFail')+': '+(j.detail||'error');
      if(r.ok) loadDocCount();
    }catch{ fs.textContent=t('noReachShort'); }
  }
  $('fileInput').onchange=e=>{ uploadFile(e.target.files[0]); e.target.value=''; };

  // ── Phase 2: "ask about an image" (image Q&A via the VLM) ──────────────────────────────────
  // Distinct from the attach-document button above (which OCRs a file into searchable text). The
  // camera button shows when GET /api/hardware reports this machine is CAPABLE of a VLM — a
  // weak/CPU-only box never sees it. If capable but the model isn't pulled yet, the first click
  // offers a size-disclosed, consent-gated one-time download (reusing pullModel's SSE progress);
  // once installed, clicking stages an image whose next Send carries it to /api/ask → the VLM.
  // A capable box is NEVER auto-pulled: the big download only happens on this explicit click.
  let _askImage=null;                                   // staged base64 image (data-URL stripped)
  let _vision={capable:false,installed:false,model:null,size_gb:null};
  let _visionPullCtrl=null;                             // in-flight consent download, for Stop
  const _dlBtn=()=>$('visionDlBtn');
  function clearVisionStage(){
    _askImage=null;
    if(_visionPullCtrl){ try{_visionPullCtrl.abort();}catch{} _visionPullCtrl=null; }
    const img=$('visionThumb'); if(img){ img.removeAttribute('src'); img.style.display=''; }
    const b=_dlBtn(); if(b) b.remove();                 // drop any injected download button
    const s=$('visionStage'); if(s) s.style.display='none';
  }
  function stageVisionImage(f){
    if(!f) return;
    const b=_dlBtn(); if(b) b.remove();                 // leaving the download prompt
    const r=new FileReader();
    r.onload=()=>{
      const url=String(r.result||'');
      _askImage=url.split(',',2)[1]||'';                // store raw base64 (backend also tolerates data-URL)
      const img=$('visionThumb'); if(img){ img.src=url; img.style.display=''; }   // thumbnail preview
      $('visionStageText').textContent=t('visionStaged');
      const s=$('visionStage'); if(s) s.style.display='flex';
      try{ $('q').focus(); }catch{}
    };
    r.readAsDataURL(f);
  }
  // Capable-but-not-installed: a one-time, size-disclosed, consent-gated download. Nothing pulls
  // until the user clicks Download; Stop aborts (the fetch closes → backend closes its Ollama pull).
  function offerVisionDownload(){
    const s=$('visionStage'); if(!s) return;
    _askImage=null;
    const img=$('visionThumb'); if(img){ img.removeAttribute('src'); img.style.display='none'; }
    const size=_vision.size_gb?(' ('+_vision.size_gb+' GB)'):'';
    $('visionStageText').textContent=t('visionDownload')+size;
    let b=_dlBtn();
    if(!b){ b=document.createElement('button'); b.id='visionDlBtn'; b.className='sbtn'; s.insertBefore(b,$('visionClear')); }
    b.textContent=t('dlBtn'); b.disabled=false; b.onclick=()=>startVisionDownload(b);
    s.style.display='flex';
  }
  async function startVisionDownload(btn){
    _visionPullCtrl=new AbortController();
    btn.textContent=t('dlStop'); btn.onclick=()=>{ if(_visionPullCtrl){ btn.disabled=true; _visionPullCtrl.abort(); } };
    try{
      await pullModel(_vision.model,{ signal:_visionPullCtrl.signal,
        onProgress:(pct,ind)=>{ $('visionStageText').textContent=t('visionDownloading')+(ind?'…':(' '+Math.round(pct)+'%')); } });
      _visionPullCtrl=null; _vision.installed=true;
      const b=_dlBtn(); if(b) b.remove();
      $('visionStageText').textContent=t('visionReady');
      $('visionInput').click();                          // proceed straight to picking the image
    }catch(e){
      _visionPullCtrl=null; btn.disabled=false;
      $('visionStageText').textContent = (e&&e.name==='AbortError') ? t('dlCancelled') : t('visionDlFail');
      btn.textContent=t('dlBtn'); btn.onclick=()=>startVisionDownload(btn);
    }
  }
  { const b=$('visionBtn'); if(b) b.onclick=()=>{ if(_vision.installed) $('visionInput').click(); else offerVisionDownload(); }; }
  { const vi=$('visionInput'); if(vi) vi.onchange=e=>{ stageVisionImage(e.target.files[0]); e.target.value=''; }; }
  { const x=$('visionClear'); if(x) x.onclick=clearVisionStage; }
  // Reveal the camera button iff this machine is CAPABLE (installed or not — the click handles the
  // download). A non-capable box never sees it (image understanding simply isn't offered there).
  (async()=>{
    try{
      const hw=await (await fetch('/api/hardware')).json();
      _vision=Object.assign(_vision, hw.vision||{});
      if(_vision.capable){ const b=$('visionBtn'); if(b) b.style.display=''; }
    }catch{}
  })();

  // Paste an image from the clipboard (a screenshot or copied photo) → OCR it.
  document.addEventListener('paste', e=>{
    const items = e.clipboardData && e.clipboardData.items; if(!items) return;
    for(const it of items){
      if(it.type && it.type.startsWith('image/')){ const f=it.getAsFile(); if(f){ e.preventDefault(); uploadFile(f); } break; }
    }
  });

  // Drag a file/image onto the window → OCR/ingest it (with a drop-cue outline). SECURITY (ALTO-3):
  // claim BOTH file drops AND link/URL drops (text/uri-list) so a dragged external link can never
  // navigate the window to attacker content (the main.js will-navigate fence is the backstop; this
  // stops it at the source). Plain-text drags into inputs are left to native behaviour.
  const _dropTypes=e=>(e.dataTransfer && Array.from(e.dataTransfer.types||[]))||[];
  ['dragover','dragenter'].forEach(ev=>document.addEventListener(ev, e=>{
    const types=_dropTypes(e);
    if(types.includes('Files')||types.includes('text/uri-list')){ e.preventDefault(); if(types.includes('Files')) document.body.classList.add('dragging'); }
  }));
  ['dragleave','dragend'].forEach(ev=>document.addEventListener(ev, ()=>document.body.classList.remove('dragging')));
  document.addEventListener('drop', e=>{
    document.body.classList.remove('dragging');
    const f=e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if(f){ e.preventDefault(); uploadFile(f); return; }
    if(_dropTypes(e).includes('text/uri-list')){ e.preventDefault(); }   // a dropped link must never navigate
  });

  let rec=null, chunks=[], keep=true;
  function showVoice(on){ $('voiceView').classList.toggle('on',on); }
  async function startVoice(){
    try{
      const stream=await navigator.mediaDevices.getUserMedia({audio:true});
      rec=new MediaRecorder(stream); chunks=[]; keep=true;
      rec.ondataavailable=ev=>chunks.push(ev.data);
      rec.onstop=async()=>{
        stream.getTracks().forEach(tr=>tr.stop()); showVoice(false);
        if(!keep) return;
        const blob=new Blob(chunks,{type:'audio/webm'}); const fd=new FormData(); fd.append('audio',blob,'recording.webm');
        const send=()=>fetch('/api/voice/transcribe',{method:'POST',body:fd});
        try{
          let r=await send();
          if(r.status===503){                 // speech model not downloaded → fetch it WITH progress, then retry (was a silent multi-minute hang)
            try{ await voiceEnsure('stt',(pct)=>toast(t('dlStt')+' '+pct+'%')); }
            catch{ toast(t('voiceUnavail')); return; }
            r=await send();
          }
          const j=await r.json();
          if(r.ok&&j.text){ q.value=j.text; autogrowQ(); q.focus(); } else toast(t('couldntCatch'));
        }catch{ toast(t('noReachShort')); }
      };
      rec.start(); showVoice(true);
    }catch{ toast(t('micPerm')); }
  }
  function stopVoice(save){ keep=save; if(rec&&rec.state==='recording') rec.stop(); else showVoice(false); }
  $('micBtn').onclick=startVoice;
  $('voiceDone').onclick=()=>stopVoice(true);
  $('voiceCancel').onclick=()=>stopVoice(false);
  $('voiceX').onclick=()=>{ if(VMODE.active) VMODE.stop(); else stopVoice(false); };

  // ============================================================================
  // Phase 1 — hands-free "voice conversation" mode. Reuses #voiceView as a state
  // machine (Listening → Thinking → Speaking → loop): WebAudio RMS silence
  // detection (no VAD model, CSP-safe), greedy STT, sentence-chunked TTS, and
  // echo-guarded barge-in. Sovereign: mic + same-origin /api only, no cloud.
  // ============================================================================
  const VMODE=(function(){
    const view=$('voiceView'), h2=view.querySelector('.vmid h2'), pEl=view.querySelector('.vmid p');
    const hint=$('voiceHint');
    // Tuning (calibrated for a weak CPU / quiet room).
    const SIL_MS=1200, MIN_UTT_MS=400, MAX_UTT_MS=15000, NO_ONSET_MS=12000, CALIB_MS=350;
    const ONSET_FRAMES=3, FLOOR_FACTOR=2.2, ABS_MIN=0.012;
    const SPEAK_ONSET_MULT=2.6, BARGE_GUARD_MS=500;      // echo defence while SPEAKING
    // Barge-in listens through the mic WHILE Vokter speaks — on speakers, Vokter's own voice
    // echoes back and self-triggers, cutting itself off. Default OFF so replies always finish;
    // reliable barge-in needs headphones/AEC (a later refinement). Flip to re-tune with headphones.
    const BARGE_ENABLED=false;

    let active=false, state='idle';
    let stream=null, rec=null, recChunks=[], ctx=null, analyser=null, buf=null, rafId=0;
    let ambient=0, framesAbove=0, silenceStart=0, spoke=false, listenStart=0;
    let ttsQ=[], ttsBusy=false, curSrc=null, curClipRes=null, curFetch=null, speakStartAt=0;
    let generating=false, unsubTok=null, bubble=null, ttsText='', ttsCursor=0, voiceAborted=false;

    function setState(s){
      state=s; view.setAttribute('data-vs',s);
      const M={listening:['listening','listeningBody'],thinking:['vmThink','vmThinkBody'],speaking:['vmSpeak','vmSpeakBody']};
      const k=M[s]; if(k){ h2.textContent=t(k[0]); pEl.textContent=t(k[1]); }
    }
    function setHint(txt){ hint.textContent=txt||''; }

    // ---- WebAudio RMS meter (CSP-safe, no dep) ----
    function startMeter(){
      buf=new Float32Array(analyser.fftSize);
      const tick=()=>{ if(!active) return; analyser.getFloatTimeDomainData(buf);
        let s=0; for(let i=0;i<buf.length;i++) s+=buf[i]*buf[i]; onRms(Math.sqrt(s/buf.length));
        rafId=requestAnimationFrame(tick); };
      rafId=requestAnimationFrame(tick);
    }
    function onRms(rms){
      const now=performance.now();
      if(state==='listening'){
        if(now-listenStart<CALIB_MS){ ambient=Math.max(ambient,rms); return; }     // learn the noise floor
        const thr=Math.max(ambient*FLOOR_FACTOR, ABS_MIN);
        if(rms>thr){ framesAbove++; if(framesAbove>=ONSET_FRAMES) spoke=true; silenceStart=0; }
        else { framesAbove=0; if(spoke){ if(!silenceStart) silenceStart=now;
          else if(now-silenceStart>SIL_MS && now-listenStart>MIN_UTT_MS) endUtterance(); } }
        if(spoke && now-listenStart>MAX_UTT_MS) endUtterance();
        if(!spoke && now-listenStart>NO_ONSET_MS){ listenStart=now; ambient=0; }    // idle → recalibrate
      } else if(state==='speaking'){
        if(!BARGE_ENABLED) return;                                                  // barge-in off → echo can't cut Vokter off
        if(now-speakStartAt<BARGE_GUARD_MS) return;                                 // ignore the clip's own onset
        const thr=Math.max(ambient*FLOOR_FACTOR, ABS_MIN)*SPEAK_ONSET_MULT;         // higher bar vs echo
        if(rms>thr){ framesAbove++; if(framesAbove>=ONSET_FRAMES+2) bargeIn(); } else framesAbove=0;
      }
    }

    // ---- listen → record → transcribe ----
    function startListening(){
      if(!active) return;
      spoke=false; framesAbove=0; silenceStart=0; ambient=0; listenStart=performance.now(); recChunks=[];
      try{ rec=new MediaRecorder(stream); rec.ondataavailable=e=>recChunks.push(e.data); rec.onstop=onRecStop; rec.start(); }
      catch{ stop(); return; }
      setState('listening'); setHint(t('vmHeadphones'));
    }
    function endUtterance(){ if(rec && rec.state==='recording'){ try{ rec.stop(); }catch{} } }
    async function onRecStop(){
      if(!active) return;
      if(!spoke){ startListening(); return; }                    // no speech captured → keep listening
      const blob=new Blob(recChunks,{type:'audio/webm'});
      setState('thinking'); setHint('');
      const fd=new FormData(); fd.append('audio',blob,'v.webm'); fd.append('fast','true');   // greedy STT
      let text='';
      try{ const r=await fetch('/api/voice/transcribe',{method:'POST',body:fd}); if(r.ok) text=((await r.json()).text||'').trim(); }catch{}
      if(!active) return;
      if(!text){ startListening(); return; }
      addUser(text); think(text);
    }

    // ---- LLM stream → chat bubble + sentence→TTS ----
    async function think(text){
      generating=true; ttsText=''; ttsCursor=0; bubble=null; voiceAborted=false;
      const ensure=()=>{ if(!bubble) bubble=addAgentStreaming(); };
      if(window.vokter && window.vokter.askStream && window.vokter.onAskToken){
        unsubTok=window.vokter.onAskToken(d=>{ ensure(); ttsText+=(d&&d.text)||''; bubble.update(ttsText); flush(false); });
        try{
          const {status,body}=await window.vokter.askStream({question:text,conversation_id:conversationId});
          if(unsubTok){ unsubTok(); unsubTok=null; }
          if(status>=200&&status<300&&body){ conversationId=body.conversation_id; ensure();
            ttsText=body.answer||ttsText;                        // authoritative answer drives TTS (tokens may not stream)
            bubble.finalize(body.answer, body.sources); if(body.history_withheld) addSysNote(t('historyUnavailable')); }
          else if(bubble){ bubble.finalize(ttsText||t('serverErr'),[], voiceAborted&&!!ttsText); }  // barge-in stop → mark the partial interrupted, like the persisted turn
        }catch{ if(unsubTok){ unsubTok(); unsubTok=null; } if(bubble) bubble.finalize(ttsText||t('noReach'),[]); }
      } else {                                                    // plain browser: non-streaming, speak the whole reply
        try{ const r=await askBackend({question:text,conversation_id:conversationId}); const j=await r.json();
          if(r.ok){ conversationId=j.conversation_id; addAgent(j.answer,j.sources); ttsText=j.answer; } else addAgent(j.detail||t('serverErr')); }
        catch{ addAgent(t('noReach')); }
      }
      flush(true); generating=false; maybeResume();
    }
    function flush(final){                                        // enqueue any newly-complete sentences
      const pending=ttsText.slice(ttsCursor), re=/[.!?…]["')\]]?(\s|$)|\n/g;
      let last=0, m; while((m=re.exec(pending))){ const end=m.index+m[0].length; enqueue(pending.slice(last,end)); last=end; }
      ttsCursor+=last;
      if(final){ const rest=ttsText.slice(ttsCursor); if(rest.trim()){ enqueue(rest); ttsCursor=ttsText.length; } }
    }

    // ---- sentence-chunked TTS queue ----
    function enqueue(raw){ const s=_ttsClean(raw); if(s.trim()){ ttsQ.push(s); pump(); } }
    async function pump(){
      if(ttsBusy) return; ttsBusy=true;
      while(active && ttsQ.length){
        const s=ttsQ.shift(); let blob=null;
        try{ curFetch=new AbortController();
          const r=await fetch('/api/voice/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:s}),signal:curFetch.signal});
          if(r.ok) blob=await r.blob();
        }catch{} curFetch=null;
        if(!active) break;
        if(blob){ if(state!=='speaking'){ setState('speaking'); setHint(t('vmHeadphones')); } await playClip(blob); }
      }
      ttsBusy=false; maybeResume();
    }
    // Play through the (already-running) AudioContext, NOT an <audio> element: Electron's autoplay
    // policy blocks HTMLMediaElement.play() without a fresh user gesture, and voice-mode playback
    // happens seconds after the entry click. Web Audio on a running context has no such gate.
    function playClip(blob){
      return new Promise(res=>{
        curClipRes=res;
        const done=()=>{ if(!curClipRes) return; curClipRes=null; res(); };
        blob.arrayBuffer().then(a=>ctx.decodeAudioData(a)).then(audioBuf=>{
          if(!active || !curClipRes){ done(); return; }
          const s=ctx.createBufferSource(); s.buffer=audioBuf; s.connect(ctx.destination); curSrc=s;
          s.onended=()=>{ if(curSrc===s) curSrc=null; done(); };
          speakStartAt=performance.now(); s.start();
        }).catch(done);
      });
    }
    function maybeResume(){ if(active && state!=='listening' && !generating && !ttsBusy && ttsQ.length===0) startListening(); }

    function bargeIn(){                                           // user talks over Vokter → stop + listen
      voiceAborted=true;                                          // mark: the partial was interrupted, not finished
      ttsQ=[];
      if(curSrc){ try{ curSrc.stop(); }catch{} curSrc=null; }
      if(curFetch){ try{ curFetch.abort(); }catch{} curFetch=null; }
      if(curClipRes){ const r=curClipRes; curClipRes=null; r(); }
      generating=false;
      if(unsubTok){ try{ unsubTok(); }catch{} unsubTok=null; }
      if(window.vokter && window.vokter.askAbort) window.vokter.askAbort();
      startListening();
    }

    async function preflight(lang){                              // ensure STT + the right voice are downloaded
      const asset=(lang==='ca'||lang==='de'||lang==='nl')?lang:'tts';
      try{ await voiceEnsure('stt',p=>setHint(t('dlStt')+' '+p+'%')); }catch{ return false; }
      try{ await voiceEnsure(asset,p=>setHint(t('dlVoice')+' '+p+'%')); }catch{ return false; }
      setHint(''); return true;
    }
    async function enter(){
      if(active) return; active=true;
      showVoice(true); view.classList.add('convo'); view.setAttribute('data-vs','thinking');
      h2.textContent=t('vmPrepare'); pEl.textContent=''; setHint('');
      let cfg={}; try{ cfg=await (await fetch('/api/config')).json(); }catch{}
      const lang=(cfg.language||'auto');
      if(lang==='auto') toast(t('vmAutoNudge'));                  // auto can't tell ca/es apart → nudge
      let acked=!!prefGet('voice_slow_ack');
      if(!acked){ try{ const hw=await (await fetch('/api/hardware')).json(); const h=hw.hardware||{};
        if(!h.gpu && (h.cpu_cores||0)<8) toast(t('vmSlow')); }catch{}      // non-blocking note (a modal gate here stalled entry)
        prefSet('voice_slow_ack','1'); }
      if(!active) return;
      try{ stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}}); }
      catch{ toast(t('micPerm')); stop(); return; }
      ctx=new (window.AudioContext||window.webkitAudioContext)();
      try{ await ctx.resume(); }catch{}                         // ensure the context is running (also used for TTS output)
      const src=ctx.createMediaStreamSource(stream); analyser=ctx.createAnalyser(); analyser.fftSize=512; src.connect(analyser);
      startMeter();
      if(!(await preflight(lang))){ toast(t('voiceUnavail')); stop(); return; }
      if(!active) return;
      startListening();
    }
    function stop(){
      active=false;
      if(rafId){ cancelAnimationFrame(rafId); rafId=0; }
      if(rec && rec.state==='recording'){ try{ rec.stop(); }catch{} } rec=null;
      ttsQ=[]; ttsBusy=false;
      if(curSrc){ try{ curSrc.stop(); }catch{} curSrc=null; }
      if(curClipRes){ const r=curClipRes; curClipRes=null; r(); }
      if(curFetch){ try{ curFetch.abort(); }catch{} curFetch=null; }
      if(unsubTok){ try{ unsubTok(); }catch{} unsubTok=null; }
      if(window.vokter && window.vokter.askAbort) window.vokter.askAbort();
      if(stream){ stream.getTracks().forEach(tr=>tr.stop()); stream=null; }
      if(ctx){ try{ ctx.close(); }catch{} ctx=null; }
      view.classList.remove('convo'); view.removeAttribute('data-vs'); showVoice(false); state='idle';
    }
    return { enter, stop, get active(){ return active; } };
  })();
  $('convoBtn').onclick=()=>VMODE.enter();
  $('voiceStop').onclick=()=>VMODE.stop();

  // Only ONE TTS playback at a time across the whole app, with INSTANT visual feedback: the
  // MOMENT the button is clicked it swaps to a spinner ("generating"), then to a Stop square
  // once audio actually plays, then back to the speaker icon when it ends/stops. On slow
  // hardware that instant swap is what tells the user the click registered, so they don't
  // re-click into stacked audio. Clicking the same active button (or any other) aborts the
  // in-flight fetch AND stops the audio first; a guard on _tts identity before play() means a
  // late/aborted fetch's audio can never start.
  // Poll-driven voice-asset download (asset='tts'|'stt'): kicks POST /api/voice/ensure, then polls
  // GET /api/voice/state, calling onPct(percent) as it progresses. Resolves when 'ready', rejects
  // on 'error'/network. Shared by read-aloud (tts), the mic (stt) and the Voice settings panel — so
  // the "downloading voice…" feedback and retry are the same everywhere, no silent hang/no-op.
  async function voiceEnsure(asset,onPct){
    try{ await fetch('/api/voice/ensure',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({asset})}); }catch{ throw new Error('net'); }
    return new Promise((resolve,reject)=>{
      const tick=async()=>{
        let st; try{ const j=await (await fetch('/api/voice/state')).json(); st=j[asset]||(j.packs&&j.packs[asset]); }catch{ return reject(new Error('net')); }
        if(!st) return reject(new Error('nostate'));
        if(st.status==='ready'){ if(onPct) onPct(100); return resolve(); }
        if(st.status==='error'){ return reject(new Error('dl')); }
        if(onPct) onPct(st.total? Math.round(st.downloaded/st.total*100):0);
        setTimeout(tick,1000);
      };
      tick();
    });
  }
  const _TIER_LK={ultralight:'mtUltralight',light:'mtLight',balanced:'mtBalanced',powerful:'mtPowerful',catalan:'mtCatalan'};   // tier → friendly-label i18n key
  // Shared model pull: POST /api/models/pull, parse the SSE, report progress/status via callbacks.
  // Single source used by the Settings picker AND the onboarding recommendation (no duplicate SSE).
  async function pullModel(name,{onProgress,onStatus,signal}={}){
    const resp=await fetch('/api/models/pull',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name}),signal});
    if(!resp.ok||!resp.body) throw new Error('no stream');
    const reader=resp.body.getReader(); const dec=new TextDecoder(); let buf='';
    while(true){ const {value,done}=await reader.read(); if(done) break; buf+=dec.decode(value,{stream:true});
      let i; while((i=buf.indexOf('\n\n'))>=0){ const frame=buf.slice(0,i); buf=buf.slice(i+2);
        const ln=frame.startsWith('data:')?frame.slice(5).trim():frame.trim(); if(!ln) continue;
        let o; try{o=JSON.parse(ln);}catch{continue;}
        if(o.error) throw new Error(o.error);
        if(o.done){ onProgress&&onProgress(100,false); onStatus&&onStatus('done',o); return; }
        onProgress&&onProgress(o.percent||0,!!o.indeterminate); onStatus&&onStatus((o.status||'').toLowerCase(),o);
      }
    }
  }
  const _SPIN='<svg class="spin" width="13" height="13" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="42 22"/></svg>';
  const _SQUARE='<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>';
  let _tts=null;   // {btn,origHTML,ctrl,audio} of the current playback, or null
  function _stopTTS(){
    const s=_tts; _tts=null; if(!s) return;
    try{ s.ctrl.abort(); }catch{}
    if(s.audio){ try{ s.audio.pause(); }catch{} if(s.audio.src) URL.revokeObjectURL(s.audio.src); }
    s.btn.classList.remove('say-on'); s.btn.removeAttribute('aria-label'); s.btn.innerHTML=s.origHTML;  // back to the read-aloud icon
  }
  // Markdown/URL/emoji → plain prose for TTS, so the voice speaks words, not "asterisk asterisk".
  // Pure string ops — CSP-safe (no innerHTML/eval). Applies to every language/voice.
  function _ttsClean(s){
    if(!s) return '';
    return s
      .replace(/```[\s\S]*?```/g,' ')                    // fenced code blocks → drop (don't read code aloud)
      .replace(/`([^`]+)`/g,'$1')                        // inline `code` → keep the word
      .replace(/!\[[^\]]*\]\([^)]*\)/g,' ')              // images → drop
      .replace(/\[([^\]]+)\]\([^)]*\)/g,'$1')            // [text](url) → text
      .replace(/<https?:\/\/[^>]+>/gi,' ')               // <autolink>
      .replace(/\bhttps?:\/\/\S+/gi,' ')                 // bare URLs → drop
      .replace(/\bwww\.\S+/gi,' ')
      .replace(/^\s{0,3}#{1,6}\s+/gm,'')                 // # headers
      .replace(/^\s{0,3}>\s?/gm,'')                      // > blockquotes
      .replace(/^\s{0,3}([-*+]|\d+[.)])\s+/gm,'')        // list markers (bullets + numbered)
      .replace(/^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/gm,' ') // --- *** ___ horizontal rules
      .replace(/(\*\*|__)(.*?)\1/g,'$2')                 // **bold** __bold__
      .replace(/(\*|_)(.*?)\1/g,'$2')                    // *italic* _italic_
      .replace(/~~(.*?)~~/g,'$1')                        // ~~strike~~
      .replace(/[#*_`~>|]/g,'')                          // any stray markdown / table punctuation
      .replace(/[\u{1F000}-\u{1FAFF}\u{2190}-\u{27BF}\u{2B00}-\u{2BFF}\u{2300}-\u{23FF}\u{FE0F}\u{200D}\u{1F1E6}-\u{1F1FF}]/gu,'') // emoji/pictographs/flags
      .replace(/[ \t]{2,}/g,' ')                         // collapse runs of spaces
      .replace(/\s*\n\s*/g,'\n').replace(/\n{2,}/g,'\n') // tidy line breaks
      .trim();
  }
  async function speak(rawText,btn){
    const text=_ttsClean(rawText);
    const toggle = _tts && _tts.btn===btn;   // clicking the SAME active button = just stop
    _stopTTS();                              // one at a time: cancel any in-progress first
    if(toggle) return;
    if(!text){ toast(t('voiceNothing')); return; }   // nothing speakable after cleaning (code-only / emoji-only)
    const ctrl=new AbortController();
    const s={btn,origHTML:btn.innerHTML,ctrl,audio:null}; _tts=s;
    // INSTANT: spinner + "…" before the audio even exists, so the click is obviously registered.
    btn.classList.add('say-on'); btn.setAttribute('aria-label',t('speaking')); btn.innerHTML=_SPIN+'<span>…</span>';
    const doFetch=()=>fetch('/api/voice/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text}),signal:ctrl.signal});
    try{
      let r=await doFetch();
      if(_tts!==s) return;                   // superseded/stopped while the request was in flight
      if(r.status===503){                    // voice not ready — WHY? (was a silent revert before)
        let reason='',asset='tts'; try{ const j=await r.json(); reason=j.reason; asset=j.asset||'tts'; }catch{}
        if(reason==='no_voice'){ _stopTTS(); toast(t('voiceNoLang')); return; }  // language no engine speaks
        const sp=btn.querySelector('span');  // model_missing → download that voice/pack, % in the button, then retry
        try{ await voiceEnsure(asset,(pct)=>{ if(_tts===s&&sp) sp.textContent=t('dlVoice')+' '+pct+'%'; }); }
        catch{ if(_tts===s) _stopTTS(); toast(t('voiceUnavail')); return; }
        if(_tts!==s) return;
        if(sp) sp.textContent='…';
        r=await doFetch();
        if(_tts!==s) return;
      }
      if(!r.ok){ _stopTTS(); toast(t('voiceUnavail')); return; }
      const blob=await r.blob();
      if(_tts!==s) return;                   // aborted during the read → never start late audio
      const a=new Audio(URL.createObjectURL(blob)); s.audio=a;
      a.onended=()=>{ if(_tts===s) _stopTTS(); };
      btn.setAttribute('aria-label',t('stopAloud')); btn.innerHTML=_SQUARE+'<span>'+t('stopAloud')+'</span>';  // PLAYING → Stop square
      a.play();
    }catch(e){
      if(e && e.name==='AbortError') return; // stopped on purpose — not an error
      if(_tts===s) _stopTTS();
      toast(t('voiceUnavail'));
    }
  }

  const settingsView=$('settingsView'), slist=$('slist'), sTitle=$('settingsTitle');
  // Was the current sub-view reached via the Settings home (→ Back returns there) or opened
  // directly from the sidebar, e.g. Documents (→ Back closes straight to the chat)?
  let settingsFromHome=true;
  const ICONS={
    documents:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M14 2v6h6" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    email:'<rect x="2" y="4" width="20" height="16" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="m22 7-10 6L2 7" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    web:'<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M3 12h18M12 3a14 14 0 0 1 4 9 14 14 0 0 1-4 9 14 14 0 0 1-4-9 14 14 0 0 1 4-9z" stroke="currentColor" stroke-width="1.8"/>',
    tasks:'<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M12 7v5l3 2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    voice:'<rect x="9" y="3" width="6" height="12" rx="3" stroke="currentColor" stroke-width="1.8"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    model:'<path d="M12 3a6 6 0 0 1 6 6c0 2.5-1.8 3.5-1.8 6H7.8C7.8 12.5 6 11.5 6 9a6 6 0 0 1 6-6z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M9 21h6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    language:'<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M3 12h18M12 3a14 14 0 0 1 4 9 14 14 0 0 1-4 9 14 14 0 0 1-4-9 14 14 0 0 1 4-9z" stroke="currentColor" stroke-width="1.8"/>',
    memory:'<path d="M6 3h11a1 1 0 0 1 1 1v17l-6.5-4L5 21V4a1 1 0 0 1 1-1z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
    people:'<circle cx="9" cy="8" r="3.2" stroke="currentColor" stroke-width="1.8"/><path d="M3.5 19a5.5 5.5 0 0 1 11 0" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><path d="M16 5.2a3.2 3.2 0 0 1 0 5.6M17.5 13.4A5.5 5.5 0 0 1 20.5 19" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    backup:'<path d="M12 3v10m0 0 4-4m-4 4-4-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    safety:'<path d="M12 3 5 6v5.5c0 4.3 3 7.3 7 8.5 4-1.2 7-4.2 7-8.5V6z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="m9 12 2 2 4-4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
  };
  const ROWS=[
    {k:'documents',lk:'rowDocuments',type:'docs'},
    {k:'memory',lk:'rowMemory',type:'memory'},
    {k:'people',lk:'rowPeople',type:'people'},
    {k:'email',lk:'rowEmail',type:'email'},
    {k:'web',lk:'rowWeb',type:'web'},
    {k:'tasks',lk:'rowTasks',type:'tasks'},
    {k:'voice',lk:'rowVoice',type:'voice'},
    {k:'model',lk:'rowModel',type:'model'},
    {k:'backup',lk:'rowBackup',type:'backup'},
    {k:'safety',lk:'rowSafety',type:'safety'},
    {k:'language',lk:'rowLanguage',type:'lang'}
  ];
  function renderHome(){
    sTitle.textContent=t('settings');
    slist.innerHTML='';
    const note=document.createElement('div');note.className='note';note.textContent=t('settingsNote');slist.appendChild(note);
    ROWS.forEach(row=>{
      const b=document.createElement(row.type==='soon'?'div':'button');
      b.className='srow'+(row.type==='soon'?' soon':'');
      let right;
      if(row.type==='soon') right='<span class="badge">'+t('soon')+'</span>';
      else if(row.k==='documents') right='<span class="rt" id="docCount"></span>';
      else if(row.k==='language') right='<span class="rt">'+((LANGS.find(l=>l.code===lang)||{}).name||'')+'</span>';
      else right='<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="m9 18 6-6-6-6" stroke="#C9C4B8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
      b.innerHTML='<span class="ic"><svg width="18" height="18" viewBox="0 0 24 24" fill="none">'+(ICONS[row.k]||'')+'</svg></span><span class="lb">'+t(row.lk)+'</span>'+right;
      if(row.type!=='soon') b.onclick=()=>openRow(row);
      slist.appendChild(b);
    });
    loadDocCount();
  }
  async function loadDocCount(){ try{const r=await fetch('/api/docs');const d=await r.json();const a=$('docCount');if(a)a.textContent=d.length;const b=$('sideDocCount');if(b)b.textContent=d.length;}catch{} }
  function openRow(row){
    settingsFromHome=true;                 // rows are only reached from the Settings home
    if(row.type==='docs') return renderDocs();
    if(row.type==='memory') return renderMemory();
    if(row.type==='people') return renderPeople();
    if(row.type==='lang') return renderLang();
    if(row.type==='email') return renderEmail();
    if(row.type==='web') return renderWeb();
    if(row.type==='tasks') return renderTasks();
    if(row.type==='model') return renderModel();
    if(row.type==='voice') return renderVoice();
    if(row.type==='backup') return renderBackup();
    if(row.type==='safety') return renderSafety();
    sTitle.textContent=t(row.lk);
    slist.innerHTML='<div class="subwrap"><div class="placeholder">'+t(row.note)+'</div></div>';
  }

  // ── Vokter's rules: render the auditable constitution + a fail-closed banner. CSP-safe
  // (mdToHtml is the escape-first markdown renderer; no raw HTML reaches the DOM).
  async function renderSafety(){
    sTitle.textContent=t('rowSafety');
    const wrap=_sub();
    try{ const s=await (await fetch('/api/safety')).json();
      if(!s || !s.ok){ const b=document.createElement('div'); b.className='swarn'; b.textContent=t('safetyBannerBad'); wrap.appendChild(b); }
    }catch{}
    const body=document.createElement('div'); body.className='md'; wrap.appendChild(body);
    try{ const md=await (await fetch('/api/safety/constitution')).text(); body.innerHTML=mdToHtml(md); }
    catch{ body.textContent=t('noReachShort'); }
  }
  function renderLang(){
    sTitle.textContent=t('rowLanguage');
    slist.innerHTML='<div class="subwrap"><div class="placeholder">'+t('langNote')+'</div></div>';
    const wrap=slist.querySelector('.subwrap');
    LANGS.forEach(l=>{
      const b=document.createElement('button');b.className='langrow';
      b.innerHTML='<span>'+l.name+'</span>'+(l.code===lang?'<span class="tick"><svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M5 13l4 4L19 7" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg></span>':'');
      b.onclick=()=>{ setLang(l.code); };
      wrap.appendChild(b);
    });
  }
  async function renderDocs(){
    sTitle.textContent=t('rowDocuments');
    slist.innerHTML='<div class="subwrap" id="docWrap"><div class="placeholder">'+t('loading')+'</div></div>';
    const wrap=$('docWrap');
    try{
      const r=await fetch('/api/docs'); const docs=await r.json();
      if(!docs.length){ wrap.innerHTML='<div class="placeholder">'+t('docsEmpty')+'</div>'; return; }
      wrap.innerHTML='';
      docs.forEach(d=>{
        const row=document.createElement('div');row.className='drow';
        row.innerHTML='<span class="dn"></span><span class="dc">'+t('passages',{n:d.chunks})+'</span><button class="del" aria-label="Delete">&times;</button>';
        row.querySelector('.dn').textContent=d.doc;
        row.querySelector('.del').onclick=async()=>{ if(!confirm(t('docDeleteConfirm',{doc:d.doc}))) return; await vapi('/api/docs/'+encodeURIComponent(d.doc)+'?confirm=true',{method:'DELETE'}); renderDocs(); toast(t('deleted')); };
        wrap.appendChild(row);
      });
    }catch{ wrap.innerHTML='<div class="placeholder">'+t('noReachShort')+'</div>'; }
  }

  // These four panels talk to admin endpoints (email/docs/subscriptions) that are NOT gated
  // on the human-session token, so they use plain fetch — same as the old wired UI did. (The
  // human-session-gated endpoints are /api/ask, /api/memory/suggest and the /api/memory CRUD;
  // those are proxied through the Electron main process, which attaches the token — not these
  // panels.) All user-controlled values are written via textContent, never interpolated into
  // innerHTML: the shell CSP only exists in Electron, so this is the real XSS guard for the
  // browser/Docker path.
  function _fmtInterval(sec){
    const m=Math.floor(sec/60);
    if(m<60) return m+'m';
    const h=Math.floor(m/60);
    return h<24 ? h+'h' : Math.floor(h/24)+'d';
  }
  function _sub(){ slist.innerHTML=''; const w=document.createElement('div'); w.className='subwrap'; slist.appendChild(w); return w; }
  function _note(wrap,key){ const n=document.createElement('div'); n.className='note'; n.textContent=t(key); wrap.appendChild(n); return n; }
  function _placeholder(text){ const p=document.createElement('div'); p.className='placeholder'; p.textContent=text; return p; }

  // ── Email: status / sync / delete. IMAP credentials are backend-only (env), never sent
  //    to the page, so there is no password field to expose — same surface as the old UI.
  async function renderEmail(){
    sTitle.textContent=t('rowEmail');
    const wrap=_sub(); _note(wrap,'noteEmail');
    const status=document.createElement('div'); status.className='smeta'; status.textContent=t('loading'); wrap.appendChild(status);
    const acts=document.createElement('div'); acts.className='sactions'; wrap.appendChild(acts);
    const syncBtn=document.createElement('button'); syncBtn.className='sbtn'; syncBtn.textContent=t('emailSync');
    const delBtn=document.createElement('button'); delBtn.className='sbtn ghost'; delBtn.textContent=t('emailDelete');
    acts.appendChild(syncBtn); acts.appendChild(delBtn);
    async function refresh(){
      try{
        const j=await (await fetch('/api/email/status')).json();
        if(!j.configured){ status.textContent=t('emailNotConfigured'); syncBtn.style.display='none'; delBtn.style.display='none'; return; }
        syncBtn.style.display='';
        status.textContent = j.synced_emails>0 ? t('emailInMemory',{n:j.synced_emails}) : t('emailNoneSynced');
        delBtn.style.display = j.synced_emails>0 ? '' : 'none';
      }catch{ status.textContent=t('noReachShort'); }
    }
    syncBtn.onclick=async()=>{
      syncBtn.disabled=true; status.textContent=t('emailSyncing');
      try{ const r=await fetch('/api/email/sync',{method:'POST'}); const j=await r.json();
        if(r.ok){ toast(t('emailSynced',{n:j.synced,e:j.errors})); await refresh(); }
        else{ status.textContent=(typeof j.detail==='string')?j.detail:t('serverErr'); }
      }catch{ status.textContent=t('noReachShort'); }
      syncBtn.disabled=false;
    };
    delBtn.onclick=async()=>{
      if(!confirm(t('emailDeleteConfirm'))) return;
      try{ const j=await (await fetch('/api/email/all?confirm=true',{method:'DELETE'})).json();
        toast(t('emailDeleted',{n:j.emails_removed})); await refresh();
      }catch{ toast(t('noReachShort')); }
    };
    refresh();
  }

  // ── Web access: the browsing allow-list (list / add / remove).
  async function renderWeb(){
    sTitle.textContent=t('rowWeb');
    const wrap=_sub(); _note(wrap,'noteWeb');
    const addrow=document.createElement('div'); addrow.className='saddrow';
    const input=document.createElement('input'); input.type='text'; input.className='sin'; input.placeholder=t('webAddPh'); input.setAttribute('autocomplete','off');
    const addBtn=document.createElement('button'); addBtn.className='sbtn'; addBtn.textContent=t('webAdd');
    addrow.appendChild(input); addrow.appendChild(addBtn); wrap.appendChild(addrow);
    const list=document.createElement('div'); wrap.appendChild(list);
    async function refresh(){
      list.innerHTML='';
      try{
        const perms=await (await fetch('/api/browse/permissions')).json();
        if(!perms.length){ list.appendChild(_placeholder(t('webEmpty'))); return; }
        perms.forEach(perm=>{
          const row=document.createElement('div'); row.className='drow';
          const dn=document.createElement('span'); dn.className='dn'; dn.textContent=perm.pattern;
          const del=document.createElement('button'); del.className='del'; del.setAttribute('aria-label',t('removeAria')); del.textContent='×';
          del.onclick=async()=>{ try{ await vapi('/api/browse/permissions/'+encodeURIComponent(perm.pattern),{method:'DELETE'}); }catch{} refresh(); };
          row.appendChild(dn); row.appendChild(del); list.appendChild(row);
        });
      }catch{ list.appendChild(_placeholder(t('noReachShort'))); }
    }
    async function add(){
      const pattern=input.value.trim(); if(!pattern) return;
      addBtn.disabled=true;
      try{ const r=await vapi('/api/browse/permissions',{method:'POST',json:{pattern}});
        if(r.ok){ input.value=''; refresh(); } else{ toast(t('webAddErr')); }
      }catch{ toast(t('noReachShort')); }
      addBtn.disabled=false;
    }
    addBtn.onclick=add;
    input.addEventListener('keydown',e=>{ if(e.key==='Enter'){e.preventDefault();add();} });
    refresh();
  }

  // ── Scheduled tasks: list / create / pause-resume / delete (pause-resume = the old UI's edit).
  async function renderTasks(){
    sTitle.textContent=t('rowTasks');
    const wrap=_sub(); _note(wrap,'noteTasks');
    const nameI=document.createElement('input'); nameI.type='text'; nameI.className='sin'; nameI.placeholder=t('taskName'); nameI.setAttribute('autocomplete','off');
    const goalI=document.createElement('input'); goalI.type='text'; goalI.className='sin'; goalI.placeholder=t('taskGoal'); goalI.setAttribute('autocomplete','off');
    const intI=document.createElement('input'); intI.type='text'; intI.className='sin'; intI.placeholder=t('taskInterval'); intI.setAttribute('autocomplete','off');
    [nameI,goalI,intI].forEach(el=>{ const f=document.createElement('div'); f.className='sfield'; f.appendChild(el); wrap.appendChild(f); });
    const createBtn=document.createElement('button'); createBtn.className='sbtn'; createBtn.textContent=t('taskCreate');
    const acts=document.createElement('div'); acts.className='sactions'; acts.appendChild(createBtn); wrap.appendChild(acts);
    const list=document.createElement('div'); list.style.marginTop='6px'; wrap.appendChild(list);
    async function refresh(){
      list.innerHTML='';
      try{
        const tasks=await (await fetch('/api/schedule')).json();
        if(!tasks.length){ list.appendChild(_placeholder(t('tasksEmpty'))); return; }
        tasks.forEach(task=>{
          const row=document.createElement('div'); row.className='drow';
          const dn=document.createElement('span'); dn.className='dn'; dn.textContent=task.name;
          const dc=document.createElement('span'); dc.className='dc'+(task.enabled?' on':''); dc.textContent=_fmtInterval(task.interval_seconds)+' · '+(task.enabled?t('taskOn'):t('taskPaused'));
          const acts2=document.createElement('span'); acts2.className='acts';
          const tg=document.createElement('button'); tg.className='sbtn mini ghost'; tg.textContent=task.enabled?t('taskPause'):t('taskResume');
          tg.onclick=async()=>{ tg.disabled=true; try{ await vapi('/api/schedule/'+task.id,{method:'PATCH',json:{enabled:!task.enabled}}); }catch{} refresh(); };
          const del=document.createElement('button'); del.className='del'; del.setAttribute('aria-label',t('removeAria')); del.textContent='×';
          del.onclick=async()=>{ if(!confirm(t('taskDeleteConfirm',{name:task.name}))) return; try{ await vapi('/api/schedule/'+task.id+'?confirm=true',{method:'DELETE'}); }catch{} refresh(); };
          acts2.appendChild(tg); acts2.appendChild(del);
          row.appendChild(dn); row.appendChild(dc); row.appendChild(acts2); list.appendChild(row);
        });
      }catch{ list.appendChild(_placeholder(t('noReachShort'))); }
    }
    createBtn.onclick=async()=>{
      const name=nameI.value.trim(), goal=goalI.value.trim(), interval=intI.value.trim();
      if(!name||!goal||!interval){ toast(t('taskFill')); return; }
      createBtn.disabled=true;
      try{ const r=await vapi('/api/schedule?confirm=true',{method:'POST',json:{name,goal,interval}});
        if(r.ok){ nameI.value='';goalI.value='';intI.value=''; refresh(); } else{ toast(t('taskCreateErr')); }
      }catch{ toast(t('noReachShort')); }
      createBtn.disabled=false;
    };
    refresh();
  }

  // ── Voice: STT + TTS model status, download-on-demand with a progress bar (voiceEnsure).
  async function renderVoice(){
    sTitle.textContent=t('rowVoice');
    const wrap=_sub();
    const note=document.createElement('div'); note.className='smeta'; note.textContent=t('voiceNote'); wrap.appendChild(note);
    async function state(){ try{ return await (await fetch('/api/voice/state')).json(); }catch{ return {}; } }
    function section(asset,titleKey,extraNotes){
      const h=document.createElement('div'); h.className='ssub'; h.textContent=t(titleKey); wrap.appendChild(h);
      const status=document.createElement('div'); status.className='smeta'; wrap.appendChild(status);
      const bar=document.createElement('div'); bar.className='dlbar'; bar.style.display='none'; const fill=document.createElement('div'); fill.className='dlfill'; bar.appendChild(fill); wrap.appendChild(bar);
      const btn=document.createElement('button'); btn.className='sbtn'; btn.textContent=t('voiceGet'); btn.style.display='none';
      const acts=document.createElement('div'); acts.className='sactions'; acts.appendChild(btn); wrap.appendChild(acts);
      (extraNotes||[]).forEach(k=>{ const n=document.createElement('div'); n.className='smeta'; n.textContent=t(k); wrap.appendChild(n); });
      async function refresh(){
        const j=await state(); const st=j[asset]||(j.packs&&j.packs[asset])||{status:'idle'};   // packs nested under j.packs
        if(st.status==='ready'){ status.textContent=t('voiceReady'); btn.style.display='none'; bar.style.display='none'; }
        else if(st.status==='downloading'){ status.textContent=t('voiceGetting'); btn.style.display='none'; bar.style.display='';
          if(st.total) fill.style.width=Math.round(st.downloaded/st.total*100)+'%'; }
        else { status.textContent=t('voiceAbsent'); btn.style.display=''; bar.style.display='none'; }
      }
      btn.onclick=async()=>{
        btn.disabled=true; btn.style.display='none'; bar.style.display=''; fill.style.width='0%'; status.textContent=t('voiceGetting');
        try{ await voiceEnsure(asset,(pct)=>{ fill.style.width=Math.max(0,Math.min(100,pct))+'%'; status.textContent=t('voiceGetting')+' '+pct+'%'; }); }
        catch{ toast(t('voiceUnavail')); }
        btn.disabled=false; refresh();
      };
      refresh();
    }
    section('stt','rowVoiceStt');
    section('tts','rowVoiceTts',['voiceLangsCovered']);
    // Downloadable per-language Piper voice packs — the languages Kokoro can't speak.
    const ph=document.createElement('div'); ph.className='ssub'; ph.textContent=t('voicePacksTitle'); wrap.appendChild(ph);
    const pn=document.createElement('div'); pn.className='smeta'; pn.textContent=t('voicePacksIntro'); wrap.appendChild(pn);
    section('ca','voicePackCa');
    section('de','voicePackDe');
    section('nl','voicePackNl');
  }

  // ── Model & tone: agent name / tone / mode / chat model, from and to /api/config.
  async function renderModel(){
    sTitle.textContent=t('rowModel');
    const wrap=_sub(); _note(wrap,'noteModel');
    // The Save button persists ONLY agent name/tone/mode — so those three live inside a bordered
    // card WITH the Save button, making the scope visually obvious. Everything below the card
    // (chat model, download, engine URL) is a separate section that applies instantly.
    const card=document.createElement('div'); card.className='scard'; wrap.appendChild(card);
    const cardH=document.createElement('div'); cardH.className='scardh'; cardH.textContent=t('secAgent'); card.appendChild(cardH);
    function field(labelKey,control){ const f=document.createElement('div'); f.className='sfield'; const l=document.createElement('label'); l.textContent=t(labelKey); f.appendChild(l); f.appendChild(control); card.appendChild(f); }
    function ssub(key){ const d=document.createElement('div'); d.className='ssub'; d.textContent=t(key); wrap.appendChild(d); return d; }

    const nameI=document.createElement('input'); nameI.type='text'; nameI.className='sin'; nameI.setAttribute('autocomplete','off'); field('modelName',nameI);
    const toneS=document.createElement('select'); toneS.className='sin';
    [['formal','toneFormal'],['neutral','toneNeutral'],['friendly','toneFriendly']].forEach(([v,k])=>{ const o=document.createElement('option'); o.value=v; o.textContent=t(k); toneS.appendChild(o); });
    field('modelTone',toneS);
    const modeS=document.createElement('select'); modeS.className='sin';
    [['conversational','modeConversational'],['productive','modeProductive']].forEach(([v,k])=>{ const o=document.createElement('option'); o.value=v; o.textContent=t(k); modeS.appendChild(o); });
    field('modelMode',modeS);
    // Reply language: 'auto' mirrors the user; a concrete value forces "reply in <lang>". Català
    // is the reliable path to Catalan (auto can't tell ca from es on a small model). Endonyms so
    // the names read the same in either UI language.
    const langS=document.createElement('select'); langS.className='sin';
    [['auto',t('langAuto')],['en','English'],['es','Español'],['ca','Català'],['fr','Français'],['it','Italiano'],['pt','Português'],['de','Deutsch'],['nl','Nederlands']]
      .forEach(([v,label])=>{ const o=document.createElement('option'); o.value=v; o.textContent=label; langS.appendChild(o); });
    field('modelLang',langS);
    const saveBtn=document.createElement('button'); saveBtn.className='sbtn'; saveBtn.textContent=t('modelSave');
    const status=document.createElement('span'); status.className='smeta';
    const acts=document.createElement('div'); acts.className='sactions'; acts.appendChild(saveBtn); acts.appendChild(status); card.appendChild(acts);
    try{ const cfg=await (await fetch('/api/config')).json();
      nameI.value=cfg.agent_name||'Vokter'; toneS.value=cfg.tone||'neutral'; modeS.value=cfg.mode||'conversational'; langS.value=cfg.language||'auto';
    }catch{ status.textContent=t('noReachShort'); }
    saveBtn.onclick=async()=>{
      saveBtn.disabled=true; status.textContent=t('modelSaving');
      try{ const r=await vapi('/api/config',{method:'PATCH',json:{
        agent_name:nameI.value.trim()||null, tone:toneS.value, mode:modeS.value, language:langS.value }});
        status.textContent=r.ok?t('modelSaved'):t('serverErr'); if(r.ok) setTimeout(()=>{status.textContent='';},2000);
      }catch{ status.textContent=t('noReachShort'); }
      saveBtn.disabled=false;
    };

    // — Chat model picker: real installed names, active checkmark, real "(current default)" —
    ssub('modelPick');
    const mlist=document.createElement('div'); mlist.className='mlist'; wrap.appendChild(mlist);
    const TICK='<svg class="tick" width="17" height="17" viewBox="0 0 24 24" fill="none"><path d="M5 13l4 4L19 7" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    async function loadModels(){ try{ return await (await fetch('/api/models')).json(); }catch{ return {models:[],active:'',default:''}; } }
    function paintPicker(data){
      mlist.textContent='';
      const active=data.active||'', def=data.default||'';
      const names=(data.models||[]).slice();
      if(active && !names.includes(active)) names.unshift(active);   // always show the active one
      if(!names.length){ const p=document.createElement('div'); p.className='smeta'; p.textContent=t('modelNone'); mlist.appendChild(p); return; }
      names.forEach(name=>{
        const row=document.createElement('button'); row.type='button'; row.className='mrow'+(name===active?' on':'');
        const n=document.createElement('span'); n.className='mn'; n.textContent=name; row.appendChild(n);
        if(name===def){ const tag=document.createElement('span'); tag.className='mtag'; tag.textContent=t('modelCurrentDefault'); row.appendChild(tag); }
        row.insertAdjacentHTML('beforeend',TICK);
        row.onclick=async()=>{
          try{ await vapi('/api/config',{method:'PATCH',json:{chat_model:name}}); }catch{}
          await refresh(); refreshModelBadge();      // instant: the check moves + the chat badge updates
        };
        mlist.appendChild(row);
      });
    }
    async function refresh(){ paintPicker(await loadModels()); }

    // — Download a model: curated one-tap pulls + free-text, live SSE progress, no terminal —
    ssub('dlTitle');
    const dlHint=document.createElement('div'); dlHint.className='smeta'; dlHint.textContent=t('dlHint'); wrap.appendChild(dlHint);
    const chips=document.createElement('div'); chips.className='mchips'; wrap.appendChild(chips);
    const nameIn=document.createElement('input'); nameIn.type='text'; nameIn.className='sin'; nameIn.placeholder=t('dlPh'); nameIn.setAttribute('autocomplete','off');
    const dlBtn=document.createElement('button'); dlBtn.className='sbtn'; dlBtn.textContent=t('dlBtn');
    const stopBtn=document.createElement('button'); stopBtn.className='sbtn ghost'; stopBtn.textContent=t('dlStop'); stopBtn.style.display='none';
    const row=document.createElement('div'); row.className='saddrow'; row.appendChild(nameIn); row.appendChild(dlBtn); row.appendChild(stopBtn); wrap.appendChild(row);
    const bar=document.createElement('div'); bar.className='dlbar'; bar.style.display='none'; const fill=document.createElement('div'); fill.className='dlfill'; bar.appendChild(fill); wrap.appendChild(bar);
    const dlStatus=document.createElement('div'); dlStatus.className='smeta'; wrap.appendChild(dlStatus);
    let pulling=false, pullCtrl=null;
    function setBar(pct,indet){ bar.style.display=''; fill.classList.toggle('indet',!!indet); if(!indet) fill.style.width=Math.max(0,Math.min(100,pct))+'%'; }
    // Stop: abort the fetch → the SSE closes → the backend's httpx stream to Ollama closes →
    // Ollama cancels the pull (it's request-scoped). No half-download keeps running.
    stopBtn.onclick=()=>{ if(pullCtrl){ stopBtn.disabled=true; pullCtrl.abort(); } };
    async function startPull(name){
      name=(name||'').trim();
      if(pulling){ dlStatus.textContent=t('dlBusy'); return; }
      if(!name){ dlStatus.textContent=t('dlNameNeeded'); return; }
      pulling=true; pullCtrl=new AbortController();
      dlBtn.disabled=true; chips.querySelectorAll('button').forEach(b=>b.disabled=true);
      stopBtn.style.display=''; stopBtn.disabled=false;
      fill.style.width='0%'; setBar(0,true); dlStatus.textContent=t('dlManifest');
      try{
        await pullModel(name,{signal:pullCtrl.signal,
          onProgress:(pct,indet)=>setBar(pct,indet),
          onStatus:(s,o)=>{ if(s==='done'){ setBar(100,false); dlStatus.textContent=t('dlDone'); return; }
            dlStatus.textContent = s.includes('verif')?t('dlVerify') : s.includes('manifest')?t('dlManifest')
              : t('dlDownloading')+' '+name+((o&&o.indeterminate)?'…':' · '+Math.round((o&&o.percent)||0)+'%'); }});
        await refresh(); nameIn.value=''; setTimeout(()=>{ bar.style.display='none'; },600);
      }catch(e){
        if(e && e.name==='AbortError'){ dlStatus.textContent=t('dlCancelled'); bar.style.display='none'; }
        else{ dlStatus.textContent=t('dlErr')+((e&&e.message)?(' — '+e.message):''); }
      }
      pulling=false; pullCtrl=null;
      dlBtn.disabled=false; chips.querySelectorAll('button').forEach(b=>b.disabled=false);
      stopBtn.style.display='none';
    }
    // Chips are built from the backend catalog (GET /api/hardware) — single source of truth, so
    // the picker and the recommendation can't drift. The recommended model gets the ✦ badge; the
    // recommendation depends on the reply language (Catalan → Salamandra), so re-badge when the
    // reply-language selector changes — passing ?lang= previews it before Save.
    async function paintChips(lang){
      chips.textContent='';
      let hw; try{ hw=await (await fetch('/api/hardware'+(lang?('?lang='+encodeURIComponent(lang)):''))).json(); }catch{ hw={}; }
      const rec=(hw.recommended||{}).model;
      (hw.catalog||[]).forEach(({tier,model,size_gb})=>{
        const b=document.createElement('button'); b.type='button'; b.className='mchip'+(model===rec?' rec':'');
        const c=document.createElement('span'); c.className='mcn'; c.textContent=model;
        const d=document.createElement('span'); d.className='mcd'; d.textContent='~'+size_gb+'GB · '+t(_TIER_LK[tier]||'');
        b.appendChild(c); b.appendChild(d);
        if(model===rec){ const badge=document.createElement('span'); badge.className='mcrec'; badge.textContent='✦ '+t('recBadge'); b.appendChild(badge); }
        b.onclick=()=>startPull(model); chips.appendChild(b);
      });
    }
    paintChips(langS.value);
    langS.addEventListener('change',()=>paintChips(langS.value));   // badge follows the reply language live
    dlBtn.onclick=()=>startPull(nameIn.value);
    nameIn.addEventListener('keydown',e=>{ if(e.key==='Enter'){ e.preventDefault(); startPull(nameIn.value); } });

    // — Advanced: point at your own engine (OFF by default; leaves the sovereign no-cloud engine) —
    ssub('advTitle');
    const tog=document.createElement('label'); tog.className='mtoggle';
    const cb=document.createElement('input'); cb.type='checkbox'; const tl=document.createElement('span'); tl.textContent=t('advEngineToggle');
    tog.appendChild(cb); tog.appendChild(tl); wrap.appendChild(tog);
    const advBox=document.createElement('div'); advBox.style.display='none'; wrap.appendChild(advBox);
    const warn=document.createElement('div'); warn.className='swarn';
    warn.insertAdjacentHTML('afterbegin','<svg width="17" height="17" viewBox="0 0 24 24" fill="none"><path d="M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>');
    const warnT=document.createElement('span'); warnT.textContent=t('advEngineWarn'); warn.appendChild(warnT); advBox.appendChild(warn);
    const urlIn=document.createElement('input'); urlIn.type='text'; urlIn.className='sin'; urlIn.placeholder=t('advEnginePh'); urlIn.setAttribute('autocomplete','off');
    const applyBtn=document.createElement('button'); applyBtn.className='sbtn'; applyBtn.textContent=t('advApply');
    const advRow=document.createElement('div'); advRow.className='saddrow'; advRow.appendChild(urlIn); advRow.appendChild(applyBtn); advBox.appendChild(advRow);
    const advHint=document.createElement('div'); advHint.className='smeta'; advHint.textContent=t('advEngineHint'); advBox.appendChild(advHint);
    async function saveEngineUrl(v){
      try{ const r=await vapi('/api/config',{method:'PATCH',json:{engine_url:v}});
        if(!r.ok){ const d=await r.json().catch(()=>({})); advHint.textContent=(typeof d.detail==='string')?d.detail:t('advEngineBad'); return false; }
        advHint.textContent=t('advEngineHint'); return true;
      }catch{ advHint.textContent=t('noReachShort'); return false; }
    }
    cb.onchange=async()=>{
      advBox.style.display=cb.checked?'':'none';
      if(!cb.checked){ urlIn.value=''; await saveEngineUrl(''); await refresh(); refreshModelBadge(); }   // OFF → back to the bundled engine
    };
    applyBtn.onclick=async()=>{
      const v=urlIn.value.trim();
      if(v && !/^https?:\/\//i.test(v)){ advHint.textContent=t('advEngineBad'); return; }
      applyBtn.disabled=true;
      if(await saveEngineUrl(v)){ await refresh(); refreshModelBadge();       // retarget the picker/pulls to the chosen engine
        advHint.textContent=t('advApplied'); setTimeout(()=>{ advHint.textContent=t('advEngineHint'); },2000); }
      applyBtn.disabled=false;
    };

    // Initial paint: load current engine_url + models together.
    const first=await loadModels();
    if(first.engine_url){ cb.checked=true; advBox.style.display=''; urlIn.value=first.engine_url; }
    paintPicker(first);
  }

  // ── Memory view — the transparency window for what Vokter remembers about you ──
  // Reads/writes go ONLY through the Electron bridge (window.vokter.memory), so the human-
  // session token that gates /api/memory never touches page JS. In a plain browser there is no
  // bridge → the panel shows "desktop app only" (deny-by-default), never a broken half-view.
  async function memCall(req){
    if(window.vokter && typeof window.vokter.memory==='function'){
      try{ return await window.vokter.memory(req); }catch{ return {status:0,body:null}; }
    }
    return {status:0,body:null};
  }

  // Restore-points surface (SPEC §1 retention) — encrypted copies of facts the user chose to forget, with
  // Restore / Delete / Delete-all. Rendered INTO a container so it is independently testable (headless seam).
  // Human-gated + oracle-safe at the route; D4-fail-closed HERE: a non-200 read shows an ERROR placeholder,
  // never an empty "no restore points" (a failure must not look like genuine emptiness). CSP-safe throughout.
  function renderRestorePointsInto(container, onChange){
    container.textContent='';
    const h=document.createElement('div'); h.className='memgrp'; h.textContent=t('rpTitle'); container.appendChild(h);
    const note=document.createElement('div'); note.className='memgrpnote'; note.textContent=t('rpIntro'); container.appendChild(note);
    const listEl=document.createElement('div'); container.appendChild(listEl);
    const allBtn=document.createElement('button'); allBtn.className='membtn'; allBtn.textContent=t('rpDeleteAll');
    allBtn.style.marginTop='8px'; allBtn.style.display='none'; container.appendChild(allBtn);
    async function load(){
      listEl.textContent=''; allBtn.style.display='none';
      const r=await vapi('/api/memory/restore-points');
      if(!r || !r.ok){ listEl.appendChild(_placeholder(t('rpError'))); return; }   // D4: error ≠ empty
      let body; try{ body=await r.json(); }catch{ listEl.appendChild(_placeholder(t('rpError'))); return; }
      const pts=(body&&body.restore_points)||[];
      if(!pts.length){ listEl.appendChild(_placeholder(t('rpEmpty'))); return; }
      allBtn.style.display='';
      pts.forEach(p=>{
        const row=document.createElement('div'); row.className='memrow';
        const main=document.createElement('div'); main.className='memmain';
        const c=document.createElement('div'); c.className='memc'; c.textContent=p.label||'—'; main.appendChild(c);  // CSP
        const bs=document.createElement('div'); bs.className='mbadges';
        const nf=document.createElement('span'); nf.className='mbadge'; nf.textContent=t('rpNFacts',{n:p.n_facts}); bs.appendChild(nf);
        main.appendChild(bs); row.appendChild(main);
        const act=document.createElement('div'); act.className='memact';
        const rb=document.createElement('button'); rb.className='membtn'; rb.textContent=t('rpRestore'); rb.setAttribute('aria-label',t('rpRestoreAria'));
        rb.onclick=async()=>{ const res=await vapi('/api/memory/restore-points/restore',{method:'POST',json:{id:p.id}});
          if(res&&res.ok){ let b; try{b=await res.json();}catch{b={};} toast(t('rpRestoredToast',{n:(b&&b.restored)||0})); if(onChange) onChange(); } };
        const db=document.createElement('button'); db.className='del'; db.textContent='×'; db.setAttribute('aria-label',t('rpDelete'));
        db.onclick=async()=>{ if(!confirm(t('rpDeleteConfirm'))) return; const res=await vapi('/api/memory/restore-points',{method:'DELETE',json:{id:p.id}});
          if(res&&res.ok){ toast(t('rpDeletedToast')); load(); } };
        act.appendChild(rb); act.appendChild(db); row.appendChild(act); listEl.appendChild(row);
      });
    }
    allBtn.onclick=async()=>{ if(!confirm(t('rpDeleteAllConfirm'))) return;
      const r=await vapi('/api/memory/restore-points'); if(r&&r.ok){ let b; try{b=await r.json();}catch{b={};}
        for(const p of ((b&&b.restore_points)||[])) await vapi('/api/memory/restore-points',{method:'DELETE',json:{id:p.id}}); }
      load(); };
    load();
  }
  try{ window.__vokterRenderRestorePoints=renderRestorePointsInto; }catch{}   // headless-visual seam

  function renderMemory(){
    sTitle.textContent=t('rowMemory');
    const wrap=_sub();
    const intro=document.createElement('div'); intro.className='note'; intro.textContent=t('memIntro'); wrap.appendChild(intro);
    const meter=document.createElement('div'); meter.className='membox'; wrap.appendChild(meter);
    const search=document.createElement('input'); search.type='text'; search.className='sin'; search.style.marginBottom='10px'; search.placeholder=t('memSearchPh'); search.setAttribute('autocomplete','off'); wrap.appendChild(search);
    const listEl=document.createElement('div'); wrap.appendChild(listEl);
    const addrow=document.createElement('div'); addrow.className='memaddrow';
    const addin=document.createElement('input'); addin.type='text'; addin.className='sin'; addin.placeholder=t('memAddPh'); addin.setAttribute('autocomplete','off');
    const addbtn=document.createElement('button'); addbtn.className='sbtn'; addbtn.textContent=t('memAdd');
    addrow.appendChild(addin); addrow.appendChild(addbtn); wrap.appendChild(addrow);
    const forget=document.createElement('button'); forget.className='memforget'; forget.textContent=t('memForgetAll'); wrap.appendChild(forget);
    const rpWrap=document.createElement('div'); rpWrap.className='memrp'; wrap.appendChild(rpWrap);   // restore points (SPEC §1)

    let all=[];
    const norm=s=>(s||'').toLowerCase();

    function renderMeter(bud){
      meter.textContent='';
      if(!bud || typeof bud.limit!=='number') return;
      const pct=bud.limit>0?Math.min(100,Math.round(bud.used/bud.limit*100)):0;
      const lab=document.createElement('div'); lab.className='memmeterlab';
      const tag=document.createElement('span'); tag.className='memtag'; tag.textContent=t('memAlwaysOn'); lab.appendChild(tag);
      const num=document.createElement('span'); num.className='memnum'; num.textContent=t('memBudget',{used:bud.used,limit:bud.limit}); lab.appendChild(num);
      const bar=document.createElement('div'); bar.className='membar'+(pct>=85?' hot':''); const fill=document.createElement('i'); fill.style.width=pct+'%'; bar.appendChild(fill);
      const note=document.createElement('div'); note.className='memnote'; note.textContent=t('memBudgetNote');
      meter.appendChild(lab); meter.appendChild(bar); meter.appendChild(note);
    }

    function badge(txt,cls){ const b=document.createElement('span'); b.className='mbadge'+(cls?' '+cls:''); b.textContent=txt; return b; }

    function factRow(f){
      const row=document.createElement('div'); row.className='memrow';
      const main=document.createElement('div'); main.className='memmain';
      const c=document.createElement('div'); c.className='memc'; c.textContent=f.content;   // CSP: user text via textContent, never innerHTML
      const bs=document.createElement('div'); bs.className='mbadges';
      // always-on is conveyed by the ALWAYS-ON group header; per-row badges are only the
      // states the header can't show — health (protected) and pinned.
      if(f.health) bs.appendChild(badge('🛡 '+t('memProtected'),'health'));
      if(f.pinned) bs.appendChild(badge('📌','pin'));
      main.appendChild(c); main.appendChild(bs); row.appendChild(main);
      const act=document.createElement('div'); act.className='memact';
      if(f.health){ const lock=document.createElement('span'); lock.className='memlock'; lock.textContent=t('memHealthNote'); act.appendChild(lock); }
      else if(f.pinned){ const u=document.createElement('button'); u.className='membtn'; u.textContent=t('memUnpin'); u.onclick=async()=>{ await memCall({op:'unpin',id:f.id}); toast(t('memUnpinnedToast')); load(); }; act.appendChild(u); }
      else { const p=document.createElement('button'); p.className='membtn'; p.textContent=t('memPin'); p.onclick=async()=>{ await memCall({op:'pin',id:f.id}); toast(t('memPinnedToast')); load(); }; act.appendChild(p); }
      const e=document.createElement('button'); e.className='memicon'; e.textContent='✎'; e.setAttribute('aria-label',t('memEdit')); e.onclick=()=>startEdit(row,f); act.appendChild(e);
      const d=document.createElement('button'); d.className='del'; d.textContent='×'; d.setAttribute('aria-label',t('removeAria'));
      d.onclick=async()=>{ if(!confirm(t('memDeleteConfirm',{fact:f.content}))) return; const r=await memCall({op:'delete',id:f.id,confirm:true}); if(r.status===200){ toast(t('memDeletedToast')); load(); } };
      act.appendChild(d); row.appendChild(act);
      return row;
    }

    function startEdit(row,f){
      row.textContent=''; row.className='memrow editing';
      const inp=document.createElement('input'); inp.type='text'; inp.className='sin'; inp.value=f.content;
      const save=document.createElement('button'); save.className='sbtn'; save.textContent=t('memEditSave');
      const cancel=document.createElement('button'); cancel.className='membtn'; cancel.textContent=t('memEditCancel');
      row.appendChild(inp); row.appendChild(save); row.appendChild(cancel); inp.focus();
      save.onclick=async()=>{ const v=inp.value.trim(); if(!v) return; await memCall({op:'edit',id:f.id,content:v}); toast(t('memSaved')); load(); };
      cancel.onclick=()=>load();
      inp.onkeydown=ev=>{ if(ev.key==='Enter') save.onclick(); else if(ev.key==='Escape') cancel.onclick(); };
    }

    function group(title,note,facts){
      if(!facts.length) return;
      const h=document.createElement('div'); h.className='memgrp'; h.textContent=title; listEl.appendChild(h);
      if(note){ const n=document.createElement('div'); n.className='memgrpnote'; n.textContent=note; listEl.appendChild(n); }
      facts.forEach(f=>listEl.appendChild(factRow(f)));
    }

    function renderList(){
      const q=norm(search.value);
      listEl.textContent='';
      if(!all.length){ listEl.appendChild(_placeholder(t('memEmpty'))); return; }
      const shown=all.filter(f=>!q || norm(f.content).indexOf(q)>=0);
      if(!shown.length){ listEl.appendChild(_placeholder(t('memNoMatch'))); return; }
      const always=shown.filter(f=>f.core).slice().sort((a,b)=>(b.health-a.health)||(b.pinned-a.pinned)||(b.created_at-a.created_at));
      const asneeded=shown.filter(f=>!f.core);   // already newest-first from list_all
      group(t('memAlwaysOn'),null,always);
      group(t('memAsNeeded'),t('memAsNeededNote'),asneeded);
    }

    async function load(){
      const r=await memCall({op:'list'});
      if(!r || r.status!==200 || !r.body){ meter.textContent=''; listEl.textContent=''; listEl.appendChild(_placeholder(t('memDesktopOnly'))); return; }
      all=r.body.memory||[];
      renderMeter(r.body.budget);
      renderList();
    }

    const refreshRP=()=>renderRestorePointsInto(rpWrap, load);   // restore points share this panel's facts loader
    search.oninput=renderList;
    async function doAdd(){ const v=addin.value.trim(); if(!v) return; addin.value=''; const r=await memCall({op:'add',content:v}); const dem=(r&&r.body&&r.body.demoted)||[]; if(dem.length) toast(t('memMoved',{n:dem.length})); load(); }
    addbtn.onclick=doAdd; addin.onkeydown=e=>{ if(e.key==='Enter') doAdd(); };
    // A full wipe is a full wipe: forget-all purges restore points too (backend), so re-render them.
    forget.onclick=async()=>{ if(!all.length) return; if(!confirm(t('memForgetAllConfirm'))) return; if(!confirm(t('memForgetAllConfirm2',{n:all.length}))) return; const r=await memCall({op:'forgetAll',confirm:true}); if(r.status===200){ toast(t('memForgotAll',{n:(r.body&&r.body.forgotten)||0})); load(); refreshRP(); } };
    load();
    refreshRP();
  }

  // ── People view — the entity layer (Phase A links + Phase B typed relations) made visible ──
  // Shows what Vokter has CONNECTED: facts that NAME a person + heuristic relations it can read
  // directly (daughter / attends / lives in). HONEST by design — it does NOT claim pronoun /
  // implicit mentions (that's Phase C). Same token bridge as the memory view (window.vokter.memory,
  // op:'entities'/'entityUnlink'/'entityMerge'); no token in page JS. CSP-safe: all user text via
  // textContent, never innerHTML. Place/org endpoints and the 'you' self node are filtered out
  // server-side (list_entities), so only real people appear here.
  function renderPeople(){
    sTitle.textContent=t('rowPeople');
    const wrap=_sub();
    const intro=document.createElement('div'); intro.className='note'; intro.textContent=t('peopleIntro'); wrap.appendChild(intro);
    const listEl=document.createElement('div'); wrap.appendChild(listEl);
    let people=[];

    // Merge control: fold THIS person into another (same person, two spellings). from = this,
    // into = the one picked. The backend adds this name as an alias of the target, so it stays
    // merged across reindex. Shown only when there's another person to merge into.
    function mergeControl(p){
      const others=people.filter(o=>o.id!==p.id);
      if(!others.length) return null;
      const sel=document.createElement('select'); sel.className='pmerge';
      const opt0=document.createElement('option'); opt0.value=''; opt0.textContent=t('peopleMerge'); sel.appendChild(opt0);
      others.forEach(o=>{ const op=document.createElement('option'); op.value=String(o.id); op.textContent=o.name; sel.appendChild(op); });
      sel.onchange=async()=>{
        const intoId=parseInt(sel.value,10); sel.value='';
        if(!intoId) return;
        const into=people.find(o=>o.id===intoId); if(!into) return;
        if(!confirm(t('peopleMergeConfirm',{from:p.name,into:into.name}))) return;
        const r=await memCall({op:'entityMerge',fromId:p.id,intoId:intoId});
        if(r && r.status===200){ toast(t('peopleMergedToast')); load(); }
      };
      return sel;
    }

    function personCard(p){
      const card=document.createElement('div'); card.className='membox';
      const head=document.createElement('div'); head.className='peoplehead';
      const nm=document.createElement('div'); nm.className='peoplename'; nm.textContent=p.name; head.appendChild(nm);  // CSP: name via textContent
      const mc=mergeControl(p); if(mc) head.appendChild(mc);
      card.appendChild(head);
      // Phase B typed connections ("Emma is your daughter", "attends Oakwood") — grounded in the
      // facts below, shown first as a concise summary.
      const conns=(p.connections||[]);
      if(conns.length){
        const lab=document.createElement('div'); lab.className='peopleconnlab'; lab.textContent=t('peopleConnections'); card.appendChild(lab);
        conns.forEach(c=>{ const d=document.createElement('div'); d.className='peopleconn'; d.textContent='— '+c; card.appendChild(d); });
      }
      // The linked facts (non-suppressed), each unlinkable if it isn't really about this person.
      const facts=(p.facts||[]).filter(f=>!f.suppressed);
      const fwrap=document.createElement('div'); fwrap.className='peoplefacts';
      facts.forEach(f=>{
        const row=document.createElement('div'); row.className='memrow';
        const main=document.createElement('div'); main.className='memmain';
        const c=document.createElement('div'); c.className='memc'; c.textContent=f.content; main.appendChild(c);  // CSP
        row.appendChild(main);
        const act=document.createElement('div'); act.className='memact';
        const x=document.createElement('button'); x.className='del'; x.textContent='×'; x.setAttribute('aria-label',t('peopleUnlinkAria'));
        x.onclick=async()=>{ if(!confirm(t('peopleUnlinkConfirm',{fact:f.content,name:p.name}))) return; const r=await memCall({op:'entityUnlink',entityId:p.id,memId:f.id}); if(r && r.status===200){ toast(t('peopleUnlinkedToast')); load(); } };
        act.appendChild(x); row.appendChild(act); fwrap.appendChild(row);
      });
      card.appendChild(fwrap);
      return card;
    }

    function render(){
      listEl.textContent='';
      if(!people.length){ listEl.appendChild(_placeholder(t('peopleEmpty'))); return; }
      people.forEach(p=>listEl.appendChild(personCard(p)));
    }

    async function load(){
      const r=await memCall({op:'entities'});
      if(!r || r.status!==200 || !r.body){ listEl.textContent=''; listEl.appendChild(_placeholder(t('peopleDesktopOnly'))); return; }
      people=r.body.entities||[];
      render();
    }
    load();
  }

  // ── Backup & recovery view — sovereign BIP39-wrapped backup/restore made visible ──
  // Same token-bridge discipline as memory/people: every /api/backup/* call goes through
  // window.vokter.backup (the human-session token lives in the Electron main process, never in
  // page JS). No bridge (plain browser) → the whole panel is deny-by-default "desktop app only".
  // The recovery phrase is shown ONCE from the setup response and never persisted anywhere — not
  // in the DOM beyond this render, not in storage. CSP-safe: all dynamic text via textContent.
  async function bkCall(req){
    if(window.vokter && typeof window.vokter.backup==='function'){
      try{ return await window.vokter.backup(req); }catch{ return {status:0,body:null}; }
    }
    return {status:0,body:null};
  }
  // Surface the backend's own message on a clean 400 (e.g. "that recovery phrase does not match
  // this backup"); fall back to a generic no-reach line for 0/5xx.
  function bkErr(r){ return (r && r.status>=400 && r.body && r.body.detail) ? r.body.detail : t('noReachShort'); }

  function renderBackup(){
    sTitle.textContent=t('rowBackup');
    const wrap=_sub();
    const intro=document.createElement('div'); intro.className='note'; intro.textContent=t('bkIntro'); wrap.appendChild(intro);
    const warn=document.createElement('div'); warn.className='swarn';
    warn.innerHTML='<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M12 9v4m0 4h.01M10.3 3.9 2 18a2 2 0 0 0 1.7 3h16.6a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    const wt=document.createElement('span'); wt.textContent=t('bkWarn'); warn.appendChild(wt); wrap.appendChild(warn);

    const setup=document.createElement('div'); wrap.appendChild(setup);
    const exportSec=document.createElement('div'); wrap.appendChild(exportSec);
    const restoreSec=document.createElement('div'); wrap.appendChild(restoreSec);

    // 3 · Restore — always available (its whole point is a brand-new install). Validates ONLY:
    //     the phrase opens the backup. Placing the DB + seeding the keychain is the orchestrator's
    //     job at boot (it owns key/DB setup), so the UI's honest end-state is "this phrase works".
    function paintRestore(){
      restoreSec.textContent='';
      const h=document.createElement('div'); h.className='ssub'; h.textContent=t('bkRestoreTitle'); restoreSec.appendChild(h);
      const n=document.createElement('div'); n.className='smeta'; n.textContent=t('bkRestoreIntro'); restoreSec.appendChild(n);
      const f1=document.createElement('div'); f1.className='sfield';
      const path=document.createElement('input'); path.type='text'; path.className='sin'; path.placeholder=t('bkRestorePathPh'); path.setAttribute('autocomplete','off'); f1.appendChild(path); restoreSec.appendChild(f1);
      const f2=document.createElement('div'); f2.className='sfield';
      const phrase=document.createElement('input'); phrase.type='text'; phrase.className='sin'; phrase.placeholder=t('bkRestorePhrasePh'); phrase.setAttribute('autocomplete','off'); phrase.setAttribute('spellcheck','false'); f2.appendChild(phrase); restoreSec.appendChild(f2);
      const acts=document.createElement('div'); acts.className='sactions';
      const btn=document.createElement('button'); btn.className='sbtn ghost'; btn.textContent=t('bkRestoreCheck'); acts.appendChild(btn); restoreSec.appendChild(acts);
      const out=document.createElement('div'); out.className='smeta'; restoreSec.appendChild(out);
      // Revealed only AFTER a valid check: the destructive apply. Its own amber warning + a second
      // confirm() — restore overwrites this install and reboots, so it's never one accidental click.
      const warn=document.createElement('div'); warn.className='swarn'; warn.style.display='none';
      warn.innerHTML='<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M12 9v4m0 4h.01M10.3 3.9 2 18a2 2 0 0 0 1.7 3h16.6a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
      const wtx=document.createElement('span'); wtx.textContent=t('bkRestoreWarn'); warn.appendChild(wtx); restoreSec.appendChild(warn);
      const acts2=document.createElement('div'); acts2.className='sactions';
      const nowBtn=document.createElement('button'); nowBtn.className='sbtn'; nowBtn.textContent=t('bkRestoreNow'); nowBtn.style.display='none'; acts2.appendChild(nowBtn); restoreSec.appendChild(acts2);
      btn.onclick=async()=>{
        const bp=path.value.trim(), ph=phrase.value.trim();
        if(!bp || !ph) return;
        btn.disabled=true; out.textContent=t('loading'); warn.style.display='none'; nowBtn.style.display='none';
        const r=await bkCall({op:'restoreValidate',backupPath:bp,phrase:ph});
        btn.disabled=false;
        if(r.status===200 && r.body && r.body.valid){
          const date=(r.body.created_at||'').slice(0,10);
          out.className='smeta ok'; out.textContent=t('bkRestoreOk',{date});
          warn.style.display=''; nowBtn.style.display='';
          nowBtn.onclick=async()=>{
            if(!confirm(t('bkRestoreConfirm',{date}))) return;
            nowBtn.disabled=true; btn.disabled=true; out.className='smeta'; out.textContent=t('bkRestoring');
            // On success MAIN reboots the app into the restored DB (the window reloads), so control
            // usually never returns here; a non-200 means staging failed — surface it and re-enable.
            let rr={status:0,body:null};
            if(window.vokter && typeof window.vokter.restore==='function'){
              try{ rr=await window.vokter.restore({backupPath:bp,phrase:ph,confirm:true}); }catch{ rr={status:0,body:null}; }
            }
            if(!(rr && rr.status===200)){ nowBtn.disabled=false; btn.disabled=false; out.className='smeta'; out.textContent=t('bkRestoreFail',{msg:bkErr(rr)}); }
          };
        }
        else { out.className='smeta'; out.textContent=bkErr(r); }
      };
    }

    // 2 · Export — needs recovery set up first (that's what wraps the backup's key). Keyless/unset
    //     installs show "set up first"; otherwise a path field → one verified snapshot.
    function paintExport(ready){
      exportSec.textContent='';
      const h=document.createElement('div'); h.className='ssub'; h.textContent=t('bkExportTitle'); exportSec.appendChild(h);
      if(!ready){ exportSec.appendChild(_placeholder(t('bkSetupFirst'))); return; }
      const n=document.createElement('div'); n.className='smeta'; n.textContent=t('bkExportNote'); exportSec.appendChild(n);
      const f=document.createElement('div'); f.className='sfield';
      const path=document.createElement('input'); path.type='text'; path.className='sin'; path.placeholder=t('bkExportPh'); path.setAttribute('autocomplete','off'); f.appendChild(path); exportSec.appendChild(f);
      const acts=document.createElement('div'); acts.className='sactions';
      const btn=document.createElement('button'); btn.className='sbtn'; btn.textContent=t('bkExport'); acts.appendChild(btn); exportSec.appendChild(acts);
      const out=document.createElement('div'); out.className='smeta'; exportSec.appendChild(out);
      btn.onclick=async()=>{
        const bp=path.value.trim(); if(!bp) return;
        btn.disabled=true; out.className='smeta'; out.textContent=t('loading');
        const r=await bkCall({op:'export',outPath:bp});
        btn.disabled=false;
        if(r.status===200 && r.body && r.body.ok){ out.className='smeta ok'; out.textContent=t('bkExported'); toast(t('bkExported')); }
        else { out.className='smeta'; out.textContent=bkErr(r); }
      };
    }

    // 1 · Set up recovery. Once ready we DON'T re-offer generate — a second setup would mint a new
    //     phrase and overwrite (salt, KEK), silently orphaning every backup made with the old one.
    function paintSetup(ready){
      setup.textContent='';
      const h=document.createElement('div'); h.className='ssub'; h.textContent=t('bkSetupTitle'); setup.appendChild(h);
      if(ready){ const r=document.createElement('div'); r.className='smeta ok'; r.textContent=t('bkReady'); setup.appendChild(r); return; }
      const n=document.createElement('div'); n.className='smeta'; n.textContent=t('bkWordsNote'); setup.appendChild(n);
      let words=12;
      const choice=document.createElement('div'); choice.className='mchips';
      [[12,'bkW12'],[24,'bkW24']].forEach(([val,key])=>{
        const lab=document.createElement('label'); lab.className='mtoggle';
        const radio=document.createElement('input'); radio.type='radio'; radio.name='bkwords'; radio.value=String(val); if(val===12) radio.checked=true;
        radio.onchange=()=>{ if(radio.checked) words=val; };
        const sp=document.createElement('span'); sp.textContent=t(key);
        lab.appendChild(radio); lab.appendChild(sp); choice.appendChild(lab);
      });
      setup.appendChild(choice);
      const acts=document.createElement('div'); acts.className='sactions';
      const gen=document.createElement('button'); gen.className='sbtn'; gen.textContent=t('bkGenerate'); acts.appendChild(gen); setup.appendChild(acts);
      const out=document.createElement('div'); out.className='smeta'; setup.appendChild(out);
      gen.onclick=async()=>{
        gen.disabled=true; out.className='smeta'; out.textContent=t('loading');
        const r=await bkCall({op:'setup',words});
        if(!(r.status===200 && r.body && r.body.mnemonic)){ gen.disabled=false; out.textContent=bkErr(r); return; }
        const m=r.body.mnemonic; showPhrase(Array.isArray(m)?m:String(m).split(' '));   // backend returns a word array
      };
    }

    // The phrase, shown ONCE. Numbered grid (write-down-in-order), then an explicit "I wrote it
    // down" gate before Finish calls confirm-written — setup isn't "done" without that attestation.
    function showPhrase(words){
      setup.textContent='';
      const h=document.createElement('div'); h.className='ssub'; h.textContent=t('bkSetupTitle'); setup.appendChild(h);
      const title=document.createElement('div'); title.className='smeta'; title.textContent=t('bkPhraseTitle'); setup.appendChild(title);
      const grid=document.createElement('div'); grid.className='bkphrase';
      words.forEach((w,i)=>{ const cell=document.createElement('div'); cell.className='bkword';
        const num=document.createElement('span'); num.className='bkn'; num.textContent=String(i+1);
        const wd=document.createElement('span'); wd.className='bkw'; wd.textContent=w;   // CSP: word via textContent
        cell.appendChild(num); cell.appendChild(wd); grid.appendChild(cell); });
      setup.appendChild(grid);
      const lab=document.createElement('label'); lab.className='mtoggle';
      const chk=document.createElement('input'); chk.type='checkbox';
      const sp=document.createElement('span'); sp.textContent=t('bkWrote');
      lab.appendChild(chk); lab.appendChild(sp); setup.appendChild(lab);
      const acts=document.createElement('div'); acts.className='sactions';
      const fin=document.createElement('button'); fin.className='sbtn'; fin.textContent=t('bkFinish'); fin.disabled=true; acts.appendChild(fin); setup.appendChild(acts);
      const out=document.createElement('div'); out.className='smeta'; setup.appendChild(out);
      chk.onchange=()=>{ fin.disabled=!chk.checked; };
      fin.onclick=async()=>{
        fin.disabled=true; out.className='smeta'; out.textContent=t('loading');
        const r=await bkCall({op:'confirmWritten'});
        if(r.status===200){ paintSetup(true); paintExport(true); toast(t('bkReady')); }
        else { fin.disabled=false; out.textContent=bkErr(r); }
      };
    }

    (async()=>{
      const r=await bkCall({op:'status'});
      if(!r || r.status===0){ wrap.textContent=''; wrap.appendChild(_placeholder(t('bkDesktopOnly'))); return; }
      const ready=!!(r.body && r.body.recovery_ready);
      paintSetup(ready); paintExport(ready); paintRestore();
    })();
  }

  // ── Shell controls: sidebar drawer, new chat, settings/docs, language, theme ──
  const appEl=$('app');
  function closeSidebar(){ appEl.classList.remove('side-open'); }
  $('navToggle').onclick=()=>appEl.classList.toggle('side-open');
  $('sideBackdrop').onclick=closeSidebar;

  function openSettings(){ renderHome(); settingsView.classList.add('on'); closeSidebar(); }
  $('sideSettings').onclick=openSettings;
  $('sideDocs').onclick=()=>{ settingsFromHome=false; settingsView.classList.add('on'); renderDocs(); closeSidebar(); };
  // Back: from a sub-view opened via the Settings home → return to the home list; otherwise
  // (Settings home itself, or a sub-view opened straight from the sidebar) → close to the chat.
  $('settingsBack').onclick=()=>{
    if(sTitle.textContent!==t('settings') && settingsFromHome){ renderHome(); }
    else { settingsView.classList.remove('on'); }
  };

  $('newChat').onclick=()=>{ conversationId=null; msgs.innerHTML=''; msgs.style.display='none'; empty.style.display=''; closeSidebar(); q.focus(); };

  // ── Conversation list (v1.2 Part B): list / resume / delete, via the token bridge (vapi). All CSP-safe
  // (DOM + textContent). The human-session token lives only in main → vapi proxies it; a plain-fetch
  // (browser) fallback 403s the gated routes, which we treat as "unavailable" (empty), not an error.
  const chatListEl=document.querySelector('.side-chatlist');
  function _relTime(ts){
    if(!ts) return '';
    const s=Math.max(0,(Date.now()/1000)-ts);
    if(s<90) return t('tNow');
    if(s<3600) return t('tMin',{n:Math.round(s/60)});
    if(s<86400) return t('tHour',{n:Math.round(s/3600)});
    return t('tDay',{n:Math.round(s/86400)});
  }
  function _chatState(kind){           // kind: 'empty' | 'error' — D4: error must NOT look like empty
    if(!chatListEl) return;
    chatListEl.innerHTML='';
    const d=document.createElement('div');
    d.className=(kind==='error')?'side-error':'side-empty';
    d.textContent=(kind==='error')?t('convListError'):t('noChats');
    chatListEl.appendChild(d);
  }
  function _renderChats(convs){
    chatListEl.innerHTML='';
    convs.forEach(c=>{
      const row=document.createElement('div'); row.className='side-chatitem'+(c.conversation_id===conversationId?' on':'');
      const open=document.createElement('button'); open.className='sci-open';
      const ti=document.createElement('div'); ti.className='sci-title'; ti.textContent=c.title||t('noChats');
      const me=document.createElement('div'); me.className='sci-meta'; me.textContent=_relTime(c.last_ts);
      open.appendChild(ti); open.appendChild(me); open.onclick=()=>openConversation(c.conversation_id);
      const del=document.createElement('button'); del.className='sci-del'; del.textContent='×';
      del.setAttribute('aria-label',t('delConv'));
      del.onclick=(e)=>{ e.stopPropagation(); deleteConversation(c.conversation_id); };
      row.appendChild(open); row.appendChild(del); chatListEl.appendChild(row);
    });
  }
  async function refreshChats(){
    if(!chatListEl) return;
    let r;
    try{ r=await vapi('/api/conversations'); }
    catch{ return _chatState('error'); }                    // D4: fetch threw → error, not empty
    if(!r.ok) return _chatState(r.status===403?'empty':'error');  // 403 (browser, no token) = unavailable
    let data; try{ data=await r.json(); }catch{ return _chatState('error'); }
    const convs=(data&&data.conversations)||[];
    if(!convs.length) return _chatState('empty');
    _renderChats(convs);
  }
  async function openConversation(id){
    let r; try{ r=await vapi('/api/conversations/'+encodeURIComponent(id)); }catch{ return; }
    if(!r.ok) return;
    let data; try{ data=await r.json(); }catch{ return; }
    conversationId=id; msgs.innerHTML=''; activate();
    (data.turns||[]).forEach(tn=>{ if(tn.role==='user') addUser(tn.content); else addAgent(tn.content,[]); });
    _renderChats.lastActive=id; closeSidebar(); scroll();
    refreshChats();                                         // re-render list so the open row shows selected
  }
  // Delete-conversation confirm (SPEC_memory_entities_provenance_v1 §1 D3.1, HALF 2). Replaces the plain
  // window.confirm: it shows the ACTUAL fact lines "also forget" would delete (a self-verifying list beats a
  // count), with the two pinned edges — EMPTY set → no tick, say "nothing learned only here" (the silence
  // rule, never an empty box); TRUNCATION → "…and N more" expands IN-DIALOG so the user never approves an
  // unseen list. Preview failure is fail-closed: no tick offered, only the messages are removed. Resolves
  // {alsoForget:bool} on confirm, null on cancel. CSP-safe: every fact line via textContent.
  function forgetConfirm(convId){
    return new Promise(resolve=>{
      const ov=document.createElement('div'); ov.className='lgn-ov'; ov.setAttribute('role','dialog'); ov.setAttribute('aria-modal','true');
      const card=document.createElement('div'); card.className='lgn-card'; ov.appendChild(card);
      const h3=document.createElement('h3'); h3.textContent=t('fgTitle'); card.appendChild(h3);
      const base=document.createElement('div'); base.className='lgn-note'; base.textContent=t('fgBase'); card.appendChild(base);
      const body=document.createElement('div'); body.className='fg-body'; card.appendChild(body);   // filled after preview
      let tick=null;
      const acts=document.createElement('div'); acts.className='lgn-acts';
      const cancel=document.createElement('button'); cancel.className='lgn-cancel'; cancel.textContent=t('fgCancel');
      const ok=document.createElement('button'); ok.className='lgn-confirm'; ok.textContent=t('fgConfirm'); ok.disabled=true;  // until the set is shown
      acts.appendChild(cancel); acts.appendChild(ok); card.appendChild(acts);
      let done=false;
      function close(val){ if(done) return; done=true; document.removeEventListener('keydown',onKey); ov.remove(); resolve(val); }
      function onKey(e){ if(e.key==='Escape') close(null); }
      cancel.addEventListener('click',()=>close(null));
      ok.addEventListener('click',()=>close({alsoForget: !!(tick && tick.checked)}));
      ov.addEventListener('click',e=>{ if(e.target===ov) close(null); });
      document.addEventListener('keydown',onKey);
      document.body.appendChild(ov); cancel.focus();
      (async()=>{
        let facts=null, failed=false;
        try{ const r=await vapi('/api/conversations/'+encodeURIComponent(convId)+'/forget-preview');
             if(r && r.ok){ const b=await r.json(); facts=(b&&b.facts)||[]; } else { failed=true; } }
        catch{ failed=true; }
        body.textContent='';
        if(failed){                                     // D4 fail-closed: never show "nothing" on a read failure
          const n=document.createElement('div'); n.className='lgn-note'; n.textContent=t('fgUnknown'); body.appendChild(n);
        } else if(!facts.length){                       // EMPTY edge — no tick, say why (silence rule)
          const n=document.createElement('div'); n.className='lgn-note'; n.textContent=t('fgNothing'); body.appendChild(n);
        } else {                                        // the facts, a tick, and a visible/expandable truncation
          const lbl=document.createElement('label'); lbl.className='fg-tick';
          tick=document.createElement('input'); tick.type='checkbox';
          const sp=document.createElement('span'); sp.textContent=' '+t('fgTick'); lbl.appendChild(tick); lbl.appendChild(sp); body.appendChild(lbl);
          const kept=document.createElement('div'); kept.className='lgn-note'; kept.textContent=t('fgKept'); body.appendChild(kept);
          const list=document.createElement('ul'); list.className='fg-list'; list.style.maxHeight='40vh'; list.style.overflowY='auto'; body.appendChild(list);
          const K=5;
          function renderLines(expanded){
            list.textContent='';
            (expanded?facts:facts.slice(0,K)).forEach(f=>{ const li=document.createElement('li'); li.textContent=f; list.appendChild(li); });  // CSP: fact text
            if(facts.length>K){
              const li=document.createElement('li'); li.className='fg-moreli';
              const more=document.createElement('button'); more.className='fg-more'; more.type='button';
              more.textContent=expanded?t('fgLess'):t('fgMore',{n:facts.length-K});
              more.onclick=e=>{ e.preventDefault(); renderLines(!expanded); };
              li.appendChild(more); list.appendChild(li);
            }
          }
          renderLines(false);
          const rn=document.createElement('div'); rn.className='lgn-note'; rn.textContent=t('fgRestoreNote'); body.appendChild(rn);
        }
        ok.disabled=false;
      })();
    });
  }
  try{ window.__vokterForgetConfirm=forgetConfirm; }catch{}   // headless-visual seam (bridge-gated like the others)

  async function deleteConversation(id){
    const res=await forgetConfirm(id);                        // D3.1 disclosure + opt-in "also forget" at the point of deletion
    if(!res) return;                                          // cancelled
    const path='/api/conversations/'+encodeURIComponent(id)+(res.alsoForget?'?also_forget=true':'');
    try{ await vapi(path,{method:'DELETE'}); }catch{}
    if(id===conversationId){ conversationId=null; msgs.innerHTML=''; msgs.style.display='none'; empty.style.display=''; }
    refreshChats();
  }
  refreshChats();                                           // initial load (and after boot the list fills)

  // Language toggle across the two languages — routes through setLang (updates the whole UI).
  $('langBtn').onclick=()=>{ const other=LANGS.find(l=>l.code!==lang); if(other) setLang(other.code); };

  // Light/dark theme, persisted. refreshShell() keeps the sidebar's dynamic labels in sync
  // (setLang can't know about them), so it's called from both applyTheme() and setLang().
  const SUN='<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="1.8"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
  const MOON='<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>';
  function loadTheme(){ return prefGet('theme'); }
  let theme = loadTheme()==='dark' ? 'dark' : 'light';
  function refreshShell(){
    const ln=$('langName'); if(ln) ln.textContent=(LANGS.find(l=>l.code===lang)||{}).name||lang;
    const ti=$('themeIcon'); if(ti) ti.innerHTML = theme==='dark' ? MOON : SUN;
    const tn=$('themeName'); if(tn) tn.textContent = t(theme==='dark'?'themeDark':'themeLight');
  }
  function applyTheme(){ document.documentElement.setAttribute('data-theme', theme); refreshShell(); }
  $('themeBtn').onclick=()=>{ theme = theme==='dark'?'light':'dark'; prefSet('theme',theme); applyTheme(); };

  // Show the resolved active chat model unobtrusively in the chat view (like other
  // assistant apps). Reads the SAME value chat.py resolves (GET /api/models .active),
  // so the badge can never disagree with what actually answers. Refreshed on load and
  // whenever the model or engine changes in Settings.
  async function refreshModelBadge(){
    const el=$('modelBadge'); if(!el) return;
    try{ const d=await (await fetch('/api/models')).json(); el.textContent=d.active||''; el.title=t('modelActiveTitle')+': '+(d.active||''); }
    catch{ el.textContent=''; }
  }

  // Onboarding: if the machine's recommended model isn't installed yet, offer a one-tap download
  // on the welcome screen. Adds value only when it should — a fresh weak machine already has the
  // Light default, so it simply won't appear. Dismissible (remembered). 100% local, CSP-safe.
  async function maybeShowRecommendation(){
    const host=$('empty'); if(!host) return;
    if(prefGet('rec_dismissed')) return;
    let hw, models;
    try{ [hw,models]=await Promise.all([(await fetch('/api/hardware')).json(),(await fetch('/api/models')).json()]); }catch{ return; }
    const rec=hw.recommended||{}, installed=(models.models||[]);
    if(!rec.model) return;                            // no recommendation (backend error) → show nothing
    const tier=rec.tier||'light';
    const haveRec = installed.includes(rec.model);
    // Honest, tier-matched expectation line — shown for EVERY machine (adapt, never block): a capable
    // box not yet upgraded is told it can run the sharper model; one already on it gets a positive
    // confirmation; a modest box is told replies are basic but private + free. Never locked out.
    const card=document.createElement('div'); card.className='reccard';
    const dismiss=()=>{ prefSet('rec_dismissed','1'); card.remove(); };
    const note=document.createElement('div'); note.className='smeta';
    const upgradable = (tier==='powerful' || tier==='balanced');   // a sharper model fits this box
    note.textContent = t(upgradable ? (haveRec ? 'expRunningBest' : 'expCapable') : 'expBasic');
    card.appendChild(note);
    if(!haveRec){
      // Recommended model not installed yet → offer it: size disclosed, one tap, opt-down ("Not now").
      const label=t(_TIER_LK[rec.tier]||'');
      const txt=document.createElement('div'); txt.className='smeta'; txt.textContent=t('recOnbA')+' '+label+' (~'+rec.size_gb+'GB). '+t('recOnbB');
      const bar=document.createElement('div'); bar.className='dlbar'; bar.style.display='none'; const fill=document.createElement('div'); fill.className='dlfill'; bar.appendChild(fill);
      const st=document.createElement('div'); st.className='smeta';
      const acts=document.createElement('div'); acts.className='recacts';
      const dl=document.createElement('button'); dl.className='sbtn'; dl.textContent=t('recGet');
      const no=document.createElement('button'); no.className='sbtn ghost'; no.textContent=t('recNo');
      acts.appendChild(dl); acts.appendChild(no);
      card.appendChild(txt); card.appendChild(bar); card.appendChild(st); card.appendChild(acts);
      no.onclick=dismiss;
      dl.onclick=async()=>{
        dl.disabled=true; no.disabled=true; bar.style.display=''; fill.style.width='0%'; st.textContent=t('dlManifest');
        try{
          await pullModel(rec.model,{
            onProgress:(pct,indet)=>{ fill.classList.toggle('indet',!!indet); if(!indet) fill.style.width=Math.max(0,Math.min(100,pct))+'%'; },
            onStatus:(s,o)=>{ st.textContent = s==='done'?t('dlDone') : s.includes('verif')?t('dlVerify') : s.includes('manifest')?t('dlManifest')
              : t('dlDownloading')+((o&&o.indeterminate)?'…':' · '+Math.round((o&&o.percent)||0)+'%'); }});
          try{ await vapi('/api/config',{method:'PATCH',json:{chat_model:rec.model}}); }catch{}
          prefSet('rec_dismissed','1');
          st.textContent=t('dlDone'); refreshModelBadge(); setTimeout(()=>card.remove(),1500);
        }catch(e){ st.textContent=t('dlErr'); dl.disabled=false; no.disabled=false; }
      };
    } else {
      // Already on the hardware-appropriate model → just the honest note + an acknowledgment.
      const acts=document.createElement('div'); acts.className='recacts';
      const ok=document.createElement('button'); ok.className='sbtn ghost'; ok.textContent=t('expOk');
      acts.appendChild(ok); card.appendChild(acts);
      ok.onclick=dismiss;
    }
    host.appendChild(card);
  }

  applyStatic();
  applyTheme();
  loadDocCount();
  refreshModelBadge();
  maybeShowRecommendation();
  q.focus();
})();
