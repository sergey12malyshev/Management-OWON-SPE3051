cls
@echo off
chcp 1251
echo Creating An Executable File....

pyinstaller --noconfirm ^
    --name "OWON-SPE3051" ^
    --paths "Owon-power-supply-driver" ^
    --hidden-import owon_ps ^
	--onefile -w  main.py ^
    --icon=image/icon.ico
	
pause
exit