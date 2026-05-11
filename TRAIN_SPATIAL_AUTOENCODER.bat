@echo off
echo Starting Spatial Autoencoder Training on Avenue and UCSD Datasets...
echo.

REM Change to the project directory
cd /d "d:\IVSS-Project"

echo Setting up Python environment...
echo.

REM Run the training script
python download_and_train_spatial_autoencoder.py

echo.
echo Training process completed. Check the logs above for details.
echo.
echo Press any key to exit...
pause >nul