// English/Arabic interface strings.
//
// Views call t("English source text"); in Arabic mode the matching entry is
// returned, otherwise the English text is kept. Keeping the English string as
// the key means a missing translation degrades to English instead of showing a
// raw identifier, and no build step is needed.

const AR = {
  // ---- shell ----
  "SmartStudent AI": "سمارت ستيودنت AI",
  "Retrieval-first study workspace": "مساحة دراسية تعتمد على الاسترجاع أولًا",
  Dashboard: "لوحة التحكم",
  "Smart search": "بحث ذكي",
  "AI assistant": "المساعد الذكي",
  Documents: "المستندات",
  Tasks: "المهام",
  Research: "البحث العلمي",
  "Semantic index ready": "فهرس المعاني جاهز",
  "Semantic unavailable": "فهرس المعاني غير متاح",
  "Loading embedding model...": "جارٍ تحميل نموذج التضمين...",
  "Index not loaded": "الفهرس غير محمّل",
  "Connecting...": "جارٍ الاتصال...",
  "Sign out": "تسجيل الخروج",
  "Language": "اللغة",
  "Account": "الحساب",
  "This view failed to render.": "تعذر عرض هذه الصفحة.",
  "Cannot reach the backend.": "لا يمكن الوصول إلى الخادم.",
  "Could not refresh metadata: {message}": "تعذر تحديث البيانات: {message}",

  // ---- auth ----
  "Welcome back": "مرحبًا بعودتك",
  "Sign in to your study workspace": "سجّل الدخول إلى مساحتك الدراسية",
  "Create your account": "أنشئ حسابك",
  "A private workspace for your own courses and materials": "مساحة خاصة بموادك ومقرراتك",
  "Sign in": "تسجيل الدخول",
  "Sign up": "إنشاء حساب",
  "Full name": "الاسم الكامل",
  "Email": "البريد الإلكتروني",
  "Password": "كلمة المرور",
  "At least 8 characters": "8 أحرف على الأقل",
  "Signing in...": "جارٍ تسجيل الدخول...",
  "Creating account...": "جارٍ إنشاء الحساب...",
  "Email or password is incorrect.": "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
  "An account with this email already exists.": "يوجد حساب مسجّل بهذا البريد بالفعل.",
  "Your session expired. Please sign in again.": "انتهت الجلسة، يرجى تسجيل الدخول من جديد.",
  "Enter a valid email address": "أدخل بريدًا إلكترونيًا صحيحًا",
  "Please enter your name": "يرجى إدخال اسمك",
  "Use at least 8 characters": "استخدم 8 أحرف على الأقل",
  "Try the demo account": "تجربة الحساب التجريبي",
  "Demo account": "حساب تجريبي",
  "Each account has its own documents, tasks and search history.": "لكل حساب مستنداته ومهامه وسجل بحثه الخاص.",
  "New here?": "ليس لديك حساب؟",
  "Already have an account?": "لديك حساب بالفعل؟",
  "Your name": "اسمك",
  "you@university.edu": "you@university.edu",

  // ---- assistant ----
  "A conversation, not a document dump. Answers use your documents when they are relevant, and every cited source stays one click away.":
    "محادثة حقيقية، لا مجرد نسخ من المستندات. يستخدم المساعد ملفاتك عند الحاجة، وكل مصدر يظهر بجانب الإجابة.",
  "New chat": "محادثة جديدة",
  "Ask anything... (Enter to send, Shift+Enter for a new line)":
    "اسأل عن أي شيء... (Enter للإرسال، Shift+Enter لسطر جديد)",
  Send: "إرسال",
  "Use my documents": "استخدم مستنداتي",
  "Thinking...": "جارٍ التفكير...",
  "{n} question in this chat": "سؤال واحد في هذه المحادثة",
  "{n} questions in this chat": "{n} أسئلة في هذه المحادثة",
  "Ask me anything about your studies": "اسألني عن أي شيء يخص دراستك",
  "Deadlines, exam coverage, project requirements, or explaining a concept - I keep the conversation in mind.":
    "المواعيد، محتوى الاختبارات، متطلبات المشاريع، أو شرح مفهوم — أتذكر سياق المحادثة.",
  "What should I study before my statistics exam?": "ماذا أذاكر قبل اختبار الإحصاء؟",
  "When is the CS301 midterm and what does it cover?": "متى اختبار CS301 النصفي وماذا يشمل؟",
  "Explain normalization in databases with an example.": "اشرح التطبيع في قواعد البيانات بمثال.",
  "Plan my week around the nearest deadlines.": "رتّب أسبوعي حسب أقرب المواعيد النهائية.",
  "From your documents": "من مستنداتك",
  "Local model": "موديل محلي",
  "Offline model on this computer": "موديل محلي على جهازك:",
  "no API key needed": "بدون مفتاح API",
  "still loading, the first reply may take longer": "لا يزال يُحمّل، أول رد قد يتأخر",
  "replies may take 10-20 seconds on CPU": "الرد يستغرق عادة 10-20 ثانية",

  // Accounts, verification, reset and the profile page
  "or": "أو",
  "Forgot your password?": "نسيت كلمة المرور؟",
  "Reset your password": "إعادة تعيين كلمة المرور",
  "Enter the email on your account and we will send a reset link.": "اكتب بريد حسابك وسنرسل رابط إعادة التعيين.",
  "Send the reset link": "أرسل رابط إعادة التعيين",
  "Back to sign in": "رجوع لتسجيل الدخول",
  "Choose a new password": "اختر كلمة مرور جديدة",
  "Your reset link works once and then expires.": "رابط إعادة التعيين يعمل مرة واحدة ثم ينتهي.",
  "Confirm the new password": "أكّد كلمة المرور الجديدة",
  "Save the new password": "احفظ كلمة المرور الجديدة",
  "The two passwords do not match.": "كلمتا المرور غير متطابقتين.",
  "Password updated. You are signed in.": "تم تحديث كلمة المرور، وأنت مسجّل الدخول.",
  "Email verification": "تأكيد البريد الإلكتروني",
  "Checking your link...": "جارٍ التحقق من الرابط...",
  "Continue to sign in": "المتابعة لتسجيل الدخول",
  "Continue": "متابعة",
  "Your email is verified. Thank you!": "تم تأكيد بريدك، شكرًا لك!",
  "No email service is configured, so use this link:": "لا توجد خدمة بريد مُعدّة، استخدم هذا الرابط:",
  "Open the reset link": "افتح رابط إعادة التعيين",
  "If that address has an account, the reset link is on its way.": "إذا كان البريد مسجّلًا فسيصل رابط إعادة التعيين.",
  "The email could not be sent.": "تعذّر إرسال البريد.",
  "Verify your email so you can recover your account.": "أكّد بريدك حتى تستطيع استعادة حسابك.",
  "Open the verification link": "افتح رابط التأكيد",
  "Send the link again": "أرسل الرابط مرة أخرى",
  "Send the verification link": "أرسل رابط التأكيد",
  "Dismiss": "إغلاق",
  "Your account": "حسابك",
  "Your name, picture and username are shown to you only.": "اسمك وصورتك ومعرّفك تظهر لك فقط.",
  "Profile": "الملف الشخصي",
  "no username yet": "لا يوجد معرّف بعد",
  "Verified": "مؤكَّد",
  "Not verified": "غير مؤكَّد",
  "Change picture": "تغيير الصورة",
  "Remove picture": "إزالة الصورة",
  "Display name": "الاسم الظاهر",
  "Username": "المعرّف (username)",
  "Your username is permanent. Ask a site administrator to change it.":
    "معرّفك ثابت ولا يمكن تغييره من هنا. تواصل مع إدارة الموقع لتغييره.",
  "At least 3 characters: letters, numbers, dot or underscore. Must be unique.": "٣ أحرف على الأقل: حروف وأرقام ونقطة أو شرطة سفلية، ويجب أن يكون فريدًا.",
  "Bio": "نبذة",
  "A short line about you and your courses": "سطر قصير عنك وعن موادك",
  "Saving...": "جارٍ الحفظ...",
  "Saved": "تم الحفظ",
  "Picture updated": "تم تحديث الصورة",
  "Sign-in details": "بيانات الدخول",
  "Status": "الحالة",
  "Verify your email so you can reset your password if you forget it.": "أكّد بريدك حتى تتمكن من إعادة تعيين كلمة المرور.",
  "Change password": "تغيير كلمة المرور",
  "Current password": "كلمة المرور الحالية",
  "New password": "كلمة المرور الجديدة",
  "Update password": "تحديث كلمة المرور",
  "Updating...": "جارٍ التحديث...",
  "Password updated. Sign in again.": "تم تحديث كلمة المرور، سجّل الدخول مرة أخرى.",
  "Preferences": "التفضيلات",
  "Open the admin site": "افتح لوحة الإدارة",
  "Sent. Check your inbox.": "أُرسل، تحقق من بريدك.",
  "Sending...": "جارٍ الإرسال...",
  "Documents only": "من المستندات فقط",
  "Documents only (fallback)": "من المستندات فقط (بديل)",
  "Model unavailable": "الموديل غير متاح",
  "I could not answer that just now.": "لم أستطع الإجابة على ذلك الآن.",
  "Chat model not connected yet.": "موديل المحادثة غير متصل بعد.",
  "The assistant is answering by quoting your documents. For ChatGPT-style replies, put an API key in":
    "المساعد يجيب حاليًا بمقتطفات من مستنداتك. لردود بأسلوب ChatGPT ضع مفتاح API في",
  "and restart the server:": "ثم أعد تشغيل الخادم:",
  "Any OpenAI-compatible provider works (Freebuff, OpenAI, Groq, Ollama). Get a Freebuff key from Account → Developer API.":
    "أي مزود متوافق مع OpenAI يعمل (Freebuff، OpenAI، Groq، Ollama). احصل على مفتاح Freebuff من الحساب ← Developer API.",

  // ---- dashboard ----
  "Loading your academic workspace...": "جارٍ تحميل مساحتك الدراسية...",
  "Good morning": "صباح الخير",
  "Good afternoon": "طاب يومك",
  "Good evening": "مساء الخير",
  "Today is {date}. {open} open tasks, {documents} documents.":
    "اليوم {date}. لديك {open} مهام مفتوحة و{documents} مستندًا.",
  "New task": "مهمة جديدة",
  "Ask the assistant": "اسأل المساعد",
  "Ask your documents, e.g. what should I study before my statistics exam?":
    "اسأل مستنداتك، مثال: ماذا أذاكر قبل اختبار الإحصاء؟",
  Search: "بحث",
  "indexed by all four systems": "مفهرسة بأربعة أنظمة",
  "Open tasks": "مهام مفتوحة",
  "{n} completed": "{n} مكتملة",
  Overdue: "متأخرة",
  "tasks past their deadline": "مهام تجاوزت موعدها",
  "Upcoming exams": "اختبارات قادمة",
  "scheduled assessments": "تقييمات مجدولة",
  "Today's tasks": "مهام اليوم",
  "Nothing due today": "لا شيء مستحق اليوم",
  "Your checked-in tasks for today will appear here.": "ستظهر هنا مهامك المستحقة اليوم.",
  "{n} task overdue": "{n} مهمة متأخرة",
  "{n} tasks overdue": "{n} مهام متأخرة",
  "Upcoming deadlines": "مواعيد نهائية قادمة",
  "No upcoming deadlines": "لا مواعيد قادمة",
  "Add a due date to a task to see it here.": "أضف تاريخ استحقاق لمهمة ليظهر هنا.",
  "No exams scheduled": "لا اختبارات مجدولة",
  "Documents in the exam category with a date appear here.": "تظهر هنا مستندات الاختبارات التي لها تاريخ.",
  Courses: "المقررات",
  "No courses yet": "لا مقررات بعد",
  "Add a course code to a document or task.": "أضف رمز مقرر إلى مستند أو مهمة.",
  Course: "المقرر",
  Docs: "مستندات",
  Open: "مفتوحة",
  "Next due": "الاستحقاق القادم",
  "Academic activity": "النشاط الدراسي",
  "Searches served": "عمليات بحث",
  "Mean response": "متوسط الاستجابة",
  "Tasks completed": "مهام مكتملة",
  "Recent searches": "أحدث عمليات البحث",
  "No searches yet": "لا عمليات بحث بعد",
  "Run a query in Smart search and it will be logged here.": "نفّذ بحثًا وسيظهر سجله هنا.",
  "No deadline": "بلا موعد",
  Today: "اليوم",
  Tomorrow: "غدًا",
  Yesterday: "أمس",
  "{n} days overdue": "متأخرة {n} أيام",
  "In {n} days": "بعد {n} أيام",
  "View": "عرض",
  "Type a question first": "اكتب سؤالك أولًا",

  // ---- documents ----
  "Academic documents": "المستندات الدراسية",
  "Everything you add here is indexed by the manual inverted index, BM25 and the semantic retriever. Uploads and edits re-index immediately.":
    "كل ما تضيفه هنا يُفهرس في الفهرس اليدوي وBM25 والاسترجاع الدلالي، ويُحدَّث فورًا بعد كل تعديل أو رفع.",
  "Upload file": "رفع ملف",
  "New document": "مستند جديد",
  "Filter by title or body text...": "تصفية بالعنوان أو النص...",
  "All categories": "كل التصنيفات",
  "{n} document": "مستند واحد",
  "{n} documents": "{n} مستندًا",
  "No documents match this filter": "لا مستندات مطابقة",
  "Clear the filters, or add a document.": "امسح عوامل التصفية أو أضف مستندًا.",
  "Add your first document to start building the collection.": "أضف أول مستند لتبدأ بناء مجموعتك.",
  Edit: "تعديل",
  Delete: "حذف",
  Cancel: "إلغاء",
  "Title": "العنوان",
  Category: "التصنيف",
  Author: "الكاتب",
  "Created date": "تاريخ الإنشاء",
  "Due date": "تاريخ الاستحقاق",
  "Only exams and assignments need a date.": "الاختبارات والواجبات فقط تحتاج تاريخًا.",
  Tags: "الوسوم",
  "Comma-separated. Tags are stored with the document but are not indexed separately.":
    "مفصولة بفواصل. تُحفظ مع المستند لكن لا تُفهرس منفصلة.",
  Body: "النص",
  "This text is what the four retrieval systems search. Minimum 20 characters.":
    "هذا النص هو ما تبحث فيه أنظمة الاسترجاع الأربعة. 20 حرفًا على الأقل.",
  "e.g. CS301 Lecture 6: Transaction Isolation": "مثال: CS301 المحاضرة 6: عزل المعاملات",
  "dr layla": "د. ليلى حسن",
  "normalization, 3nf, sql": "تطبيع, 3nf, sql",
  "Lecture notes, assignment brief, study notes...": "ملاحظات محاضرة، وصف واجب، ملاحظات مذاكرة...",
  "Create document": "إنشاء مستند",
  "Save changes": "حفظ التغييرات",
  "Saving...": "جارٍ الحفظ...",
  "Cancel": "إلغاء",
  "Upload a document": "رفع مستند",
  "File (.txt, .md, .pdf, max 5 MB)": "ملف (.txt, .md, .pdf، بحد أقصى 5 ميجابايت)",
  "PDF text is extracted with pypdf. Scanned PDFs without a text layer are rejected.":
    "يُستخرج نص PDF باستخدام pypdf، وملفات PDF الممسوحة بدون طبقة نصية مرفوضة.",
  "Title (optional)": "العنوان (اختياري)",
  "Defaults to the file name": "يُستخدم اسم الملف افتراضيًا",
  "Due date (optional)": "تاريخ الاستحقاق (اختياري)",
  "Upload and index": "رفع وفهرسة",
  "Uploading...": "جارٍ الرفع...",
  "Choose a file first.": "اختر ملفًا أولًا.",
  "No tags": "لا وسوم",
  "No author recorded": "لا كاتب مسجل",
  "Created: {date}": "أُنشئ: {date}",
  "Indexed: {date}": "فُهرس: {date}",
  "Author: {name}": "الكاتب: {name}",
  Close: "إغلاق",
  "Delete {id}?": "حذف {id}؟",
  "Delete document": "حذف المستند",
  "Unknown category": "تصنيف غير معروف",
  "Any": "الكل",
  "All courses": "كل المقررات",
  "Course": "المقرر",
  "Name": "الاسم",
  "revision, embeddings": "مراجعة, تضمينات",

  // ---- tasks ----
  "Tasks and deadlines": "المهام والمواعيد",
  "Tasks are stored as records and projected into the search index, so questions like \"which tasks are due this week?\" retrieve them alongside documents.":
    "المهام محفوظة كسجلات ومفهرسة، لذا سؤال مثل «أي مهام مستحقة هذا الأسبوع؟» يسترجعها مع المستندات.",
  "all": "الكل",
  "open": "مفتوحة",
  "completed": "مكتملة",
  "Mark {title} as {state}": "تحديد {title} كـ{state}",
  "Uncategorised": "بدون تصنيف",
  "Details": "التفاصيل",
  "What exactly needs to be done?": "ما المطلوب بالتحديد؟",
  "Priority": "الأولوية",
  "Completed": "مكتملة",
  "Edit task": "تعديل مهمة",
  "Create task": "إنشاء مهمة",
  "No tasks here": "لا مهام",
  "Complete a task and it will appear in this list.": "أكمل مهمة لتظهر هنا.",
  "Create a task to start tracking your deadlines.": "أنشئ مهمة لتبدأ متابعة مواعيدك.",
  "{open} open / {total} shown": "{open} مفتوحة / {total} معروضة",
  "Delete {id}?": "حذف {id}؟",
  "Delete task": "حذف المهمة",
  "The task will be removed from your workspace and from the search index.": "ستُحذف المهمة من مساحتك ومن الفهرس.",
  "e.g. Finish the CS320 evaluation table": "مثال: إنهاء جدول تقييم CS320",
  "low": "منخفضة",
  "medium": "متوسطة",
  "high": "عالية",
  "high priority": "أولوية عالية",
  "medium priority": "أولوية متوسطة",
  "low priority": "أولوية منخفضة",
  "task record": "سجل مهمة",
  "Today's tasks": "مهام اليوم",

  // ---- search ----
  "Retrieval first: every result is ranked by an explicit algorithm. Open a document, inspect its score, or compare all four systems on the same query.":
    "الاسترجاع أولًا: كل نتيجة مرتبة بخوارزمية واضحة. افتح المستند، افحص درجته، أو قارن الأنظمة الأربعة على نفس الاستعلام.",
  "Ask in natural English, e.g. which tasks have deadlines this week?":
    "اسأل بلغتك، مثال: أي المهام لها مواعيد هذا الأسبوع؟",
  "Top results": "عدد النتائج",
  "Compare all four": "قارن الأربعة",
  "Hybrid alpha (semantic weight)": "وزن الدلالي في الهجين (alpha)",
  "Fusion": "الدمج",
  "Weighted": "مرجّح",
  "Metadata filters": "عوامل تصفية",
  "(applied after retrieval, before ranking)": "(تُطبّق بعد الاسترجاع وقبل الترتيب)",
  "Due on or before": "مستحق في أو قبل",
  "Include task records": "تضمين السجلات",
  "Yes": "نعم",
  "No": "لا",
  "Clear filters": "مسح التصفية",
  "Filters restrict candidates; they do not change the ranking formula.": "التصفية تحدّ المرشحين ولا تغيّر معادلة الترتيب.",
  "Start with a question": "ابدأ بسؤال",
  "These examples are real queries from the evaluation set. Click one to run it through the selected retrieval method.":
    "هذه أمثلة حقيقية من مجموعة التقييم. اضغط أحدها لتشغيله بالطريقة المختارة.",
  "Results": "النتائج",
  "No documents matched": "لا نتائج مطابقة",
  "Try fewer or different words, switch to the semantic method, or clear the filters.":
    "جرّب كلمات أقل أو مختلفة، أو انتقل للطريقة الدلالية، أو امسح التصفية.",
  "Open document": "فتح المستند",
  "Why this rank?": "لماذا هذه الرتبة؟",
  "Hide scoring": "إخفاء التفاصيل",
  "Ask about this": "اسأل عن هذا",
  "Matched index terms:": "مصطلحات مطابقة:",
  "Side-by-side comparison": "مقارنة جنبًا إلى جنب",
  "Same query, same top {n}, four ranking functions": "نفس الاستعلام ونفس أعلى {n}، أربع دوال ترتيب",
  "How this score was produced": "كيف حُسبت هذه الدرجة",
  "results": "نتائج",
  "{n} results in {ms} ms": "{n} نتيجة في {ms} مللي ثانية",
  "Running {method} retrieval...": "جارٍ تنفيذ استرجاع {method}...",
  "Searching...": "جارٍ البحث...",
  "Comparing...": "جارٍ المقارنة...",
  "No results": "لا نتائج",
  "{n} results": "{n} نتيجة",
  "Matched": "مطابقة",
  "Due {date}": "الاستحقاق {date}",

  // ---- research ----
  "Research": "البحث العلمي",
  "Retrieval evaluation": "تقييم الاسترجاع",
  "Run the four systems over the judged query set and read the metrics: precision, recall, NDCG, MRR and latency.":
    "شغّل الأنظمة الأربعة على مجموعة استعلامات محكّمة واقرأ المقاييس: الدقة والاستدعاء وNDCG وMRR والزمن.",
  "Run evaluation": "تشغيل التقييم",
  "Running...": "جارٍ التشغيل...",
  "Download report": "تنزيل التقرير",
  "Metric": "المقياس",
  "System": "النظام",
  "Queries": "الاستعلامات",
  "Not run yet": "لم يُشغّل بعد",
  "Run the evaluation to produce a report.": "شغّل التقييم لإنتاج تقرير.",

  // ---- ui helpers ----
  "Course description": "وصف المقرر",
  "Lecture notes": "ملاحظات محاضرة",
  "Assignment": "واجب",
  "Project": "مشروع",
  "Exam": "اختبار",
  "Announcement": "إعلان",
  "Study notes": "ملاحظات مذاكرة",
  "Other": "أخرى",
  "Task": "مهمة",
  "Keyword baseline": "الكلمات المفتاحية",
  "BM25": "BM25",
  "Semantic": "دلالي",
  "Hybrid": "هجين",
  "Working...": "جارٍ العمل...",
  "Close dialog": "إغلاق",
  "No date": "بلا تاريخ",

  // ---- research panel ----
  "Research and evaluation": "البحث والتقييم",
  "queries": "استعلام",
  "Query": "الاستعلام",
  "Query type": "نوع الاستعلام",
  "Type": "النوع",
  "Judged relevant": "وثائق ذات صلة",
  "Empty": "فارغة",
  "Retrieved": "المسترجع",
  "Run at": "وقت التشغيل",
  "Queries / judgments": "الاستعلامات / الأحكام",
  "Top-k": "أعلى k",
  "Hybrid fusion": "دمج الهجين",
  "Semantic model": "نموذج المعاني",
  "Embedding index": "فهرس التضمين",
  "Preprocessing": "المعالجة المسبقة",
  "Index": "الفهرس",
  "Runtime": "البيئة",
  "Run configuration": "إعدادات التشغيل",
  "Warnings": "تحذيرات",
  "Evaluation query set": "مجموعة استعلامات التقييم",
  "Show queries and their relevance judgments": "عرض {n} استعلامًا وأحكام صلتها",
  "No evaluation run yet": "لم يُشغّل التقييم بعد",
  "Run the evaluation to measure all selected systems on the judged query set. Numbers appear only after the run completes; nothing is pre-filled or estimated.":
    "شغّل التقييم لقياس كل الأنظمة المختارة على مجموعة الاستعلامات المحكّمة. لا تظهر الأرقام إلا بعد انتهاء التشغيل، ولا شيء مسبق أو مقدّر.",
  "Run evaluation now": "تشغيل التقييم الآن",
  "24 queries × selected systems, typically a few seconds on CPU.":
    "24 استعلامًا × الأنظمة المختارة، عادةً ثوانٍ قليلة على المعالج.",
  "Aggregate results": "النتائج الإجمالية",
  "Download Markdown": "تنزيل Markdown",
  "Download JSON": "تنزيل JSON",
  "By query type": "حسب نوع الاستعلام",
  "Per-query results": "النتائج لكل استعلام",
  "Run a new evaluation": "تشغيل تقييم جديد",
  "Cut-off k": "حد k",
  "Weighted min-max": "موزون (min-max)",
  "Reciprocal rank fusion": "دمج الرتب التبادلي",
  "Hybrid alpha": "ألفا الهجين",
  "0 = BM25 only, 1 = semantic only": "0 = BM25 فقط، 1 = دلالي فقط",
  "Run evaluation": "تشغيل التقييم",
  "Runs against your own documents and the 24 pre-judged queries.":
    "يُشغّل على مستنداتك أنت وعلى 24 استعلامًا محكّمًا.",
  "Running evaluation...": "جارٍ تشغيل التقييم...",
  "Indexing current data and ranking every query for each selected system...":
    "جارٍ فهرسة البيانات الحالية وترتيب كل استعلام لكل نظام مختار...",
  "Evaluation finished; report written to reports/": "انتهى التقييم وحُفظ التقرير.",
  "Keep at least one retrieval system selected": "أبقِ نظام استرجاع واحدًا على الأقل",

  // ---- task categories (lowercase keys from the API) ----
  "assignment": "واجب",
  "exam prep": "تحضير اختبار",
  "study": "مذاكرة",
  "project": "مشروع",
  "admin": "إداري",
  "personal": "شخصي",
  "queries shown": "استعلامًا معروضًا",

  // ---- confirmations ----
  "Delete document": "حذف المستند",
  "Delete task": "حذف المهمة",
  "\"{title}\" will be removed from the database and from the search index. This cannot be undone.":
    "سيُحذف «{title}» من قاعدة البيانات ومن فهرس البحث. لا يمكن التراجع عن ذلك.",

  // ---- community ----
  Community: "المجتمع",
  "Share questions, topics and files with other students and discuss together.":
    "شارك أسئلتك ومواضيعك وملفاتك مع زملائك وتناقش معًا.",
  "No posts yet": "لا منشورات بعد",
  "Be the first to share a question or a file.": "كن أول من يشارك سؤالًا أو ملفًا.",
  "New post": "منشور جديد",
  "Search posts...": "بحث في المنشورات...",
  "comments": "تعليقات",
  "Delete post?": "حذف المنشور؟",
  "This will remove the post and its comments.": "سيُحذف المنشور وتعليقاته.",
  "Posted": "تم النشر",
  "Post": "منشور",
  "Comments": "التعليقات",
  "No comments yet.": "لا تعليقات بعد.",
  "Write a comment...": "اكتب تعليقًا...",
  "Question or topic": "سؤال أو موضوع",
  "Ask a question or share notes...": "اسأل سؤالًا أو شارك ملاحظات...",
  "Posting...": "جارٍ النشر...",

  // ---- extra ----
  "Attachment (optional)": "مرفق (اختياري)",
  "Course (optional)": "مقرر (اختياري)",
  Deleted: "تم الحذف",
  "Google sign-in is unavailable right now.": "تسجيل الدخول عبر Google غير متاح الآن.",
  Message: "الرسالة",
};

let locale = "en";
const listeners = new Set();

export function applyDocumentLocale() {
  document.documentElement.lang = locale;
  document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
}

// Translates the static shell (sidebar, footer). Views call t() themselves.
export function applyTranslations(root = document) {
  root.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
  root.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
    node.setAttribute("placeholder", t(node.dataset.i18nPlaceholder));
  });
}

export function getLocale() {
  return locale;
}

export function isRTL() {
  return locale === "ar";
}

export function onLocaleChange(callback) {
  listeners.add(callback);
  return () => listeners.delete(callback);
}

export function setLocale(next, { notify = true } = {}) {
  locale = next === "ar" ? "ar" : "en";
  try {
    localStorage.setItem("smartstudent.locale", locale);
  } catch {
    // Private mode: the choice simply does not persist.
  }
  applyDocumentLocale();
  if (notify) listeners.forEach((callback) => callback(locale));
}

export function storedLocale() {
  try {
    return localStorage.getItem("smartstudent.locale") || "en";
  } catch {
    return "en";
  }
}

export function t(text, vars) {
  const template = locale === "ar" ? AR[text] ?? text : text;
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (_, key) => (vars[key] ?? ""));
}

// Locale used by the assistant request so a new conversation starts in the
// interface language rather than always in English.
export function localeName() {
  return locale;
}
