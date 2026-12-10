# Báo cáo Đóng gói & Ký số APK Phát hành (`AND-020` · `RDL-10-US-004`)

> **Thời điểm xác minh:** `2026-12-10T19:28:31+07:00`  
> **Tệp phát hành:** `android-app/app/build/outputs/apk/release/app-release.apk`  
> **SHA-256 tệp APK:** `a33186e35ef8e4b9f2fdaeaf0f8cc3c8473bae8c0911f12b70dc1520bce9954d`

## 1. Kết quả kiểm chứng chữ ký số & cấu trúc bản dựng Release

| Hạng mục kiểm chứng | Kết quả thực tế | Trạng thái |
|---|---|:---:|
| **Tên gói & Phiên bản** | `com.hienvla05.deviceinspection` · `v1.0` (`versionCode=1`) | **PASS** |
| **Tương thích Android** | `minSdk = 26` (Android 8.0+) · `targetSdk = 37` | **PASS** |
| **Dung lượng & DEX** | **`64.01 MB`** (`67,123,526` bytes) · `1` `classes.dex` · ABI `arm64-v8a, armeabi-v7a, x86, x86_64` | **PASS** |
| **Chữ ký số (`apksigner`)** | `v2=True`, `v3=True`, `RSA 2048-bit`, không dùng chứng chỉ Debug (`is_debug=False`) | **PASS** |
| **Chủ thể chứng chỉ (DN)** | `CN=RefurbCheck Release, OU=Refurbished Device Lifecycle, O=ICTU DATN, L=Thai Nguyen, ST=Thai Nguyen, C=VN` | **PASS** |
| **Vân tay chứng chỉ SHA-256** | `c4c21ed50a5a665605c7e9c11ab68105f9a4d39d4b339337bcc17e72be349d60` | **PASS** |
| **Căn chỉnh bộ nhớ (`zipalign -p 4`)** | 4-byte page alignment cho `24` thư viện native `.so` | **PASS** |
| **Tối ưu R8 & Bảo mật Manifest** | `debuggable=False`, `obfuscated_ui=285` lớp, `0` quyền Storage | **PASS** |

## 2. Danh sách quyền yêu cầu trong `app-release.apk`

- `android.permission.ACCESS_NETWORK_STATE`
- `android.permission.CAMERA`
- `android.permission.FOREGROUND_SERVICE`
- `android.permission.INTERNET`
- `android.permission.RECEIVE_BOOT_COMPLETED`
- `android.permission.WAKE_LOCK`
- `com.hienvla05.deviceinspection.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`

## 3. Kiểm chứng cài đặt sạch trên thiết bị Android vật lý

| Tiêu chí trên thiết bị thật | Kết quả đo thực tế | Trạng thái |
|---|---|:---:|
| **Thiết bị vật lý** | `Xiaomi 24069RA21C (Android 16 / API 36)` | **PASS** |
| **Cài đặt sạch (`adb install`)** | `Success`, `apkSigningVersion=3`, `flags=[HAS_CODE ALLOW_CLEAR_USER_DATA]` | **PASS** |
| **Khởi động lạnh (`am start -W`)** | **`284 ms`** (`0` crash Logcat `AndroidRuntime:E`) | **PASS** |

## 4. Quy trình tái tạo bản dựng ký số cục bộ (không lưu khóa lên Git)

```powershell
make android-keystore          # Tạo PKCS12 RSA-2048 & android-app/keystore.properties (gitignored)
make build-android-release     # Biên dịch & ký số app-release.apk với R8 full-app optimization
make verify-android-release    # Xác minh chữ ký apksigner v2/v3, zipalign, manifest & R8 mapping
```
