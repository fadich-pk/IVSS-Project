@echo off
cd /d "d:\IVSS-Project"

echo Starting standalone Spatial Autoencoder training on all datasets...
python train_spatial_autoencoder_by_dataset_standalone.py

echo Training completed!
pause