@echo off
cd /d "%~dp0"
echo dur > "data\BEKCI_DUR"
echo Otomatik duzen durduruldu: yeni program acilmaz. Tekrar baslatmak icin HER_SEYI_BASLAT.bat
echo Calisan 5080 uretimini de durdurmak icin resim klasorundeki DURDUR_4K.bat dosyasini ac.
timeout /t 8 >nul
