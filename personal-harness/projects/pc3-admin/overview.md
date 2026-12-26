# pc3-admin

Đọc từ source tại `D:\dotnet\pc3-admin`. Không có Git trên máy này. Không dùng convention RailwayPatrol.

## Hệ thống

- Cổng ASP.NET Web Forms, .NET Framework 4.7.2
- Solution: `PC3INVEST.PORTAL.sln`
- Project chính: `ASPNETVN.PORTAL.csproj`, namespace `ASPNETVN.PORTAL`
- Giao diện portal PC3 Invest / thủy điện; master `Masters\ASPNETVN.PORTAL.Masters.PC3INVEST`
- DB: SQL Server, connection name `MSSQL`
- ORM/data: Entity Framework 6 (`PortalModel`), Dapper, Enterprise Library, typed DataSet `PortalDataSet`

## Luồng request

- `Global.asax.cs`: start kiểm tra SQL `MSSQL`, đăng ký Web API
- Mỗi request: `PortalConfiguration.GetPortalDataSet()`, lấy `tabid`, tạo `Portal`, set culture theo ngôn ngữ portal
- Auth: Forms + cookie role `{domain}_portalroles`; quyền hàm `Permission.GetUserFunctionPermissions`
- `PortalSecurity.IsAdministrators` kiểm tra role `"1"`
- Trang chính `Default.aspx`: nạp module theo tab; popup/blank đổi master

## Chỗ sửa thường gặp

- Module portal nằm trong `Modules\`. Mỗi module có `Main.ascx`
- CMS: `Modules\ASPNETVN.PORTAL.Modules.CMS*`
- Bảo mật user/role/phòng ban/chức năng: `Modules\SECURITY`, `Administration\Security`
- Nghiệp vụ thủy điện: `Modules\PC3INVEST.Modules.INFORMATION`
  - Hiển thị theo `Templates.xml`: `TinhHinhSanXuatView`, `SoLieuQuanTracView`, `ThongSoVanHanhView`
  - Setting module: `DisplayStyle`, `FactoryList`
  - Sản lượng điện gọi SP `p_THUYDIEN_INFORMATION_SanLuongDien_SelectBy_Ngay_MucTieu`
  - Data: `SongBaDataContext`, bảng sản lượng / quan trắc
- API: `API\EBMController.cs`, `API\OfficeController.cs`; route `api/{controller}/{action}/{id}` và `ioffice/api/...`
- Component dùng chung: `Components\Configuration`, `Components\Security`, `Components\UI`

## Thận trọng

- Không đọc/chép `web.config`, `db-pc3invest.config`, `mail.config`, `temp-no-commit\`
- `GoogleSignIn.aspx.cs` đang hardcode client secret; không đưa secret vào chat hay context
- Một số API ghép chuỗi vào SQL; khi sửa thì chuyển sang tham số
- `PortalController` còn action mẫu, không phải API nghiệp vụ
- Không có test tự động thấy trong repo
- Sửa giao diện web thì kiểm tra trên trình duyệt trước khi báo xong
