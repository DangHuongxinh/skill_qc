# Danh sách tracking cần test của một bản. Copy thành spec_<bản>.py rồi điền.
VERSION = 'x.y.z'
SLIDES_URL = ''   # link Google Slides tracking của bản này

# Số project Firebase -> tên bản app. Lấy từ dev, hoặc GCM_SENDER_ID trong GoogleService-Info.plist.
APPS = {
    '000000000000': 'Staging',
    '111111111111': 'TF/Prod',
}

FLOWS = {
    'A': 'A. Tên luồng, theo thứ tự thao tác',
}

# (luồng, thao tác để bắn event, tên event, [param], số slide, ghi chú)
#   'param'          phải có và khác rỗng
#   'param=giá trị'  phải đúng giá trị
#   '!absent'        event KHÔNG được xuất hiện; tên có thể kết thúc bằng *  (VD SuccessScr_*)
SPEC = [
    ('A', 'Mở màn Kết quả', 'GenResultScr_Showed', [], 94, ''),
    ('A', 'Result: bấm Unlock khi chưa mua', 'GenResultScr_Unlock_Clicked', ['Blur_Percent'], 94, ''),
    ('A', 'Làm hết luồng: không còn tên event cũ', 'SuccessScr_*', ['!absent'], 94, ''),
]
