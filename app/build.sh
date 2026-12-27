#!/bin/sh
set -e; cd "$(dirname "$0")"
T=$HOME/Android/Sdk/build-tools/34.0.0; J=$HOME/Android/Sdk/platforms/android-34/android.jar
rm -rf build; mkdir -p build/gen build/cls
$T/aapt2 compile --dir src/main/res -o build/res.zip
mkdir -p build/assets/lang; cp ../lang/*.json build/assets/lang/
$T/aapt2 link -I $J --manifest src/main/AndroidManifest.xml --java build/gen -A build/assets -o build/unsigned.apk build/res.zip
ZXING=libs/zxing-core-3.5.3.jar
javac -nowarn -parameters --release 11 -classpath $J:$ZXING -d build/cls $(find src/main/java build/gen -name '*.java')
$T/d8 --lib $J --min-api 30 --output build $(find build/cls -name '*.class') $ZXING
python3 -c "import zipfile; zipfile.ZipFile('build/unsigned.apk','a').write('build/classes.dex','classes.dex')"
$T/zipalign -f 4 build/unsigned.apk build/aligned.apk
[ -f key.jks ] || keytool -genkeypair -keystore key.jks -storepass android -keypass android -alias k -keyalg RSA -validity 10000 -dname CN=remote 2>/dev/null
$T/apksigner sign --ks key.jks --ks-pass pass:android --out build/longarm.apk build/aligned.apk
