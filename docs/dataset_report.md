# Dataset Inspection and Validation Report
**Generated:** 2026-10-28T04:08:32.986275Z
**Source Directory:** `/Users/dheerajkurupati/Desktop/aquaculture-ai/data/raw`

## Summary of Discovered Datasets

| Dataset Name | Total Size (MB) | CSV Files Found | Images Found | Retraction Warnings |
|:---|:---|:---|:---|:---|
| `depond_fi` | 16.57 MB | 0 | 586 | None |
| `fwi-continuous-monitoring` | 6.9 MB | 15 | 0 | None |
| `fwi-farm-data-india` | 4.78 MB | 5 | 0 | ⚠️ YES (Excluded from training) |

## Detailed Dataset Inspection

### Dataset: `depond_fi`
- **Path:** `/Users/dheerajkurupati/Desktop/aquaculture-ai/data/raw/depond_fi`
- **Total Storage Size:** 16.57 MB
**Image Statistics:**
- Total Images: 586
- Extensions: {'.jpg': 586}
- Categories / Subfolders: Annotated underwater fish detection dataset from pond environments, Etroplus_maculatus, Valid, Images, Labels, Test, Images, Labels, Train, Images

---

### Dataset: `fwi-continuous-monitoring`
- **Path:** `/Users/dheerajkurupati/Desktop/aquaculture-ai/data/raw/fwi-continuous-monitoring`
- **Total Storage Size:** 6.9 MB

**Key CSV Files:**
#### File: `QC_Flags.csv` (0.002 MB)
- Sampled Rows: 10
- Columns (3): Flag_Color, Flag_Name, Description

#### File: `ara2_858b914c.csv` (0.088 MB)
- Sampled Rows: 2338
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.89, Max=16.57, Mean=7.332
  - `pH`: Min=6.77, Max=8.65, Mean=8.184
  - `Temperature (°C)`: Min=23.4, Max=29.6, Mean=26.219

#### File: `ara2_0677080b.csv` (0.116 MB)
- Sampled Rows: 3042
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=20.23, Mean=5.498
  - `pH`: Min=0.0, Max=8.84, Mean=8.52
  - `Temperature (°C)`: Min=0.0, Max=29.8, Mean=25.939

#### File: `ara2_6ca69422.csv` (0.148 MB)
- Sampled Rows: 3776
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=21.93, Mean=7.659
  - `pH`: Min=0.0, Max=9.2, Mean=8.445
  - `Temperature (°C)`: Min=0.0, Max=32.4, Mean=26.209

#### File: `ara2_148f1633.csv` (0.09 MB)
- Sampled Rows: 2298
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=21.67, Mean=7.522
  - `pH`: Min=0.0, Max=9.07, Mean=8.427
  - `Temperature (°C)`: Min=0.0, Max=28.6, Mean=26.285

#### File: `ProDSS_and_Photometer.csv` (0.011 MB)
- Sampled Rows: 287
- Columns (9): Pond ID, Date, Time (IST), Ammonia (Photometer—TAN NH3-N), Chl-a (ProDSS—ug/L), DO (ProDSS—mg/L), pH (ProDSS/Pen*), Temperature (ProDSS—C), QC_Flag
- **Numeric Parameter Ranges:**
  - `Ammonia (Photometer—TAN NH3-N)`: Min=0.01, Max=1.88, Mean=0.465
  - `Chl-a (ProDSS—ug/L)`: Min=10.05, Max=172.85, Mean=63.726
  - `DO (ProDSS—mg/L)`: Min=1.7, Max=18.36, Mean=5.103
  - `pH (ProDSS/Pen*)`: Min=7.88, Max=10.48, Mean=8.354
  - `Temperature (ProDSS—C)`: Min=24.5, Max=28.6, Mean=26.181

#### File: `ara2_29660d32.csv` (0.213 MB)
- Sampled Rows: 5592
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=19.91, Mean=5.223
  - `pH`: Min=0.0, Max=9.02, Mean=8.15
  - `Temperature (°C)`: Min=0.0, Max=29.7, Mean=25.798

#### File: `ara2_176528d3.csv` (0.16 MB)
- Sampled Rows: 4149
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=20.59, Mean=5.746
  - `pH`: Min=0.0, Max=8.85, Mean=8.65
  - `Temperature (°C)`: Min=0.0, Max=28.2, Mean=25.662

#### File: `Key_Events.csv` (0.002 MB)
- Sampled Rows: 22
- Columns (5): Device Installation, Calibration, and Key Event Summary for Data Campaign, , , , 

#### File: `ara2_3b2f3973.csv` (0.195 MB)
- Sampled Rows: 4930
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=24.48, Mean=8.983
  - `pH`: Min=0.0, Max=8.98, Mean=8.269
  - `Temperature (°C)`: Min=0.0, Max=28.8, Mean=26.155

#### File: `ProDSS_vs_Continuous_Monitors_Comparison.csv` (0.007 MB)
- Sampled Rows: 32
- Columns (24): , , , , , Time of Data Collection, , , DO (mg/L),  ...
- **Numeric Parameter Ranges:**
  - ``: Min=0.29, Max=39.0, Mean=14.169
  - `DO (mg/L)`: Min=0.6, Max=14.5, Mean=5.682
  - `pH (-)`: Min=7.72, Max=8.32, Mean=7.991
  - `Temperature (℃)`: Min=27.9, Max=32.3, Mean=30.125

#### File: `ara2_c9cdacda.csv` (0.21 MB)
- Sampled Rows: 5477
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.18, Max=19.48, Mean=8.529
  - `pH`: Min=7.46, Max=8.69, Mean=8.328
  - `Temperature (°C)`: Min=23.8, Max=29.6, Mean=26.014

#### File: `ara2_4f79fc8d.csv` (0.17 MB)
- Sampled Rows: 4436
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=22.42, Mean=6.978
  - `pH`: Min=0.0, Max=9.01, Mean=8.674
  - `Temperature (°C)`: Min=0.0, Max=28.9, Mean=25.846

#### File: `ara2_0f143c64.csv` (0.174 MB)
- Sampled Rows: 4470
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=20.84, Mean=9.134
  - `pH`: Min=0.0, Max=9.02, Mean=8.672
  - `Temperature (°C)`: Min=0.0, Max=29.7, Mean=26.069

#### File: `ara2_45e1cde5.csv` (0.17 MB)
- Sampled Rows: 4414
- Columns (7): Date/Time (IST), DO (mg/L), pH, Temperature (°C), QC_Flag_DateTime, QC_Flag_DO, QC_Flag_pH
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.0, Max=22.35, Mean=7.534
  - `pH`: Min=0.0, Max=8.58, Mean=8.387
  - `Temperature (°C)`: Min=0.0, Max=33.5, Mean=25.943


---

### Dataset: `fwi-farm-data-india`
- **Path:** `/Users/dheerajkurupati/Desktop/aquaculture-ai/data/raw/fwi-farm-data-india`
- **Total Storage Size:** 4.78 MB

**Key CSV Files:**
#### File: `water_quality_nellore_retracted.csv` (0.316 MB)
> ⚠️ **DATA QUALITY ALERT**: This file is associated with documented retracted measurements. It must NOT be used for model training.
- Sampled Rows: 1136
- Columns (52): pond_id, region, Date of data collection, Time of data collection, Type, Is follow up, Is follow up possible, Reason follow up not possible, Group, Pond status ...
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.6, Max=14.2, Mean=6.397
  - `pH`: Min=7.48, Max=9.78, Mean=8.127
  - `Temp (in °C)`: Min=24.1, Max=37.9, Mean=31.126
  - `Individuals air gulping`: Min=0.0, Max=800.0, Mean=0.722
  - `Individuals tail splashing`: Min=0.0, Max=48.0, Mean=0.594
  - `Dead fish`: Min=0.0, Max=15.0, Mean=0.07
  - `Feed amount (kg)`: Min=5.0, Max=2100.0, Mean=124.835
  - `Stocking density (per acre)`: Min=848.0, Max=46512.0, Mean=3853.14

#### File: `stocking_harvest.csv` (0.374 MB)
- Sampled Rows: 1699
- Columns (48): pond_id, region, Event date, Initial entry, Pond status, Type, Logged by, Data verification method, Data verified by, Data verification notes ...
- **Numeric Parameter Ranges:**
  - `Current fish stocking density per acre`: Min=0.0, Max=235294.0, Mean=5075.207
  - `Average fish weight (in grams)`: Min=1.0, Max=2400.0, Mean=497.42
  - `Intended fish stocking density (per acre)`: Min=700.0, Max=235294.0, Mean=8836.847
  - `Actual fish stocking density (per acre)`: Min=440.0, Max=235294.0, Mean=9082.841
  - `Fish purchases diverted`: Min=0.0, Max=15637.0, Mean=116.369
  - `Did the farmer do pond preparation?`: Min=0.0, Max=1.0, Mean=0.271
  - `Fish harvested (total, in kg)`: Min=140.0, Max=5000000.0, Mean=44812.46
  - `Fish left in the pond (total, in individuals)`: Min=0.0, Max=400000.0, Mean=6462.54

#### File: `water_quality.csv` (3.142 MB)
- Sampled Rows: 12431
- Columns (53): pond_id, region, Date of data collection, Time of data collection, Type, Is follow up, Is follow up possible, Reason follow up not possible, Group, Pond status ...
- **Numeric Parameter Ranges:**
  - `DO (mg/L)`: Min=0.1, Max=26.0, Mean=6.839
  - `pH`: Min=6.71, Max=9.32, Mean=8.248
  - `Temp (in °C)`: Min=21.4, Max=37.8, Mean=28.922
  - `Individuals air gulping`: Min=0.0, Max=10000.0, Mean=8.489
  - `Individuals tail splashing`: Min=0.0, Max=35.0, Mean=0.217
  - `Dead fish`: Min=0.0, Max=2717.0, Mean=1.97
  - `Stocking density (per acre)`: Min=0.0, Max=235294.0, Mean=10705.593
  - `Weight`: Min=4.0, Max=1800.0, Mean=547.235

#### File: `dropouts.csv` (0.019 MB)
- Sampled Rows: 128
- Columns (8): pond_id, region, Date of drop out, Added by, Tenancy type, Pond measurements, Reason, Further details on reason
- **Numeric Parameter Ranges:**
  - `Pond measurements`: Min=0.0, Max=111.0, Mean=29.773

#### File: `enrolled_ponds.csv` (0.079 MB)
- Sampled Rows: 324
- Columns (20): pond_id, region, Date of data collection, Enrollment mechanism, Added by, Property area in acres, Pond area in acres, Depth in meters, Status, Measurements ...
- **Numeric Parameter Ranges:**
  - `Property area in acres`: Min=0.25, Max=60.0, Mean=15.275
  - `Pond area in acres`: Min=0.13, Max=54.0, Mean=14.255
  - `Depth in meters`: Min=1.0, Max=11.0, Mean=1.91
  - `Measurements`: Min=0.0, Max=170.0, Mean=41.867


---
