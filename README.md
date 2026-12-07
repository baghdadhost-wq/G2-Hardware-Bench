# G2 Hardware Bench

مختبر مستقل لمقارنة تشغيل نظام G2 الأصلي ونظام معدل على نفس نموذج العتاد. يتضمن المحاكي كتبعـية Git مثبتة على مراجعة محددة. لا يتصل بالنظارة.

## التشغيل

يتطلب Python 3.9+ وGit. لتنفيذ الفيرموير تحتاج أيضا Docker مع دعم حاويات Linux ARM64.

```sh
git clone --recurse-submodules https://github.com/baghdadhost-wq/G2-Hardware-Bench.git
cd G2-Hardware-Bench
python3 bench.py verify
python3 -m unittest test_bench
python3 blackwall/blackwall scenarios
docker pull --platform linux/arm64 ghcr.io/hmmhmmhm/blackwall-renode@sha256:4f5f20c390e8c0d2b6336cdb708023cd2110e98ebaed9ae59f995bc057cbc0f8
python3 bench.py compare --boot /path/to/boot.bin --stock /path/to/stock-main.bin --candidate /path/to/modified-main.bin --output /path/to/new-private-report
```

تستخدم المقارنة محمل إقلاع Blackwall المرجعي لإصدار 2.4.0.24 وصورة main الخام المطابقة، وتتحقق من بصمتيهما. يجب أن تحتفظ الصورة المعدلة بطول main الأصلي وبقيمتي مؤشر المكدس وعنوان إعادة الضبط. ملفات OTA المجمعة لا تصلح كمدخل مباشر. يطبق المختبر نفس اللوحة والذاكرة والسيناريو على الطرفين. لا يعدل أي حد من حدود المحاكي لتمرير الاختبار.

يتضمن comparison.json سبب التوقف، عداد البرنامج، نقاط التنفيذ، ومخالفات الوصول. إذا غيّر النظام المعدل عناوين الدوال، فقد لا تعود نقاط الرصد المسماة تعبر عن نفس الوظائف. راجع مجلدي stock وcandidate وسجل Renode لتفسير النتيجة. قد تحتوي المخرجات على نسخ من ذاكرة الفيرموير. احتفظ بها خارج المستودع.

## دقة النموذج

يمثل نموذج Blackwall جانبا واحدا من النظارة ويبدأ من محمل الإقلاع. يستخدم قيما تجريبية للتوقيت وبعض الأجهزة الطرفية. نجاح التجربة لا يثبت عمل النظارة كاملة أو سلامة التثبيت والاسترداد. لا توجد صور فيرموير ضمن المستودع.

المصدر الرسمي يصف مساحة تطبيقات Even Hub بمقاس 576 × 288. لا يستخدم المختبر هذا الرقم لتغيير لوحة المحاكاة أو خريطة الذاكرة. نموذج التنفيذ مثبت على النسخة أدناه، وتتولى أداة التحقق مطابقة بصمات مكوناته الستة.

- [مرجع Even Realities الرسمي لمساحة التطبيق](https://github.com/even-realities/everything-evenhub/blob/ff9d3b9a8861cd4a71032c16657a3352f8733cb2/harness/checklists/design-guidelines.md)
- [نموذج Blackwall وحدوده](https://github.com/hmmhmmhm/blackwall/blob/f8f632ae0a8e6146dfbbe6279b440ac8c82ccefa/docs/data/original-boot-stock24-profile.json)

## اختبار واجهة عربية على 2.4.0.24

يولد السكربت صورة main تجريبية بتعريب تسع عبارات ثابتة. يرسم الفيرموير كل عبارة من مورد خط مضمن. يدعم هذا الإصدار لوحة الأخبار في الاختبار، أما الرسائل الحرة والإشعارات بالعربية واختيار اللغة من الإعدادات فلم تنفذ. يتطلب البناء Pillow مع RAQM وخط Noto Sans Arabic Regular المطابق للبصمة المسجلة في السكربت.

```sh
python3 firmware/build_arabic_ui.py stock-main.bin /usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf main-arabic-ui.bin
```

شغلت النسختان مرتين لكل منهما على Renode 1.17.0 Linux x86-64 مع نموذج Blackwall المثبت. استعملت النسختان نفس محمل الإقلاع ونفس ملفات العتاد ونفس سيناريو الإدخال. تم تكييف مسارات الملفات للمضيف. يحتوي firmware/dashboard-runs.json على القياسات عند بلوغ نفس نقطة التقاط اللوحة. تحقق الاختبار من تطابق الإطار مع ذاكرة العرض. لم تختبر عملية تثبيت أو استرداد على نظارة.

[سجل تطوير العربية ونتائج اختبار الرسم وخطة التثبيت والاسترداد](HANDOFF.md)
