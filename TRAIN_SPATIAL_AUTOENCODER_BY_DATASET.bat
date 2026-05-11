@echo off
cd /d "d:\IVSS-Project"

echo Training Spatial Autoencoder on Avenue dataset...
python manage.py train_spatial_autoencoder_by_dataset --dataset avenue --epochs 5 --batch-size 4

echo Training Spatial Autoencoder on UCSD dataset...
python manage.py train_spatial_autoencoder_by_dataset --dataset ucsd --epochs 5 --batch-size 4

echo Training Spatial Autoencoder on Aboda dataset...
python manage.py train_spatial_autoencoder_by_dataset --dataset aboda --epochs 5 --batch-size 4

echo Training Spatial Autoencoder on SCVD dataset...
python manage.py train_spatial_autoencoder_by_dataset --dataset scvd --epochs 5 --batch-size 4

echo All dataset training completed!
pause