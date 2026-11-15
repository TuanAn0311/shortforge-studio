# Hướng dẫn cho AI viết script ShortForge Studio

File này là tài liệu độc lập: gửi nguyên file cho AI kèm chủ đề là có thể yêu cầu viết kịch bản JSON cho ShortForge Studio. AI không cần đọc mã nguồn hay những tài liệu khác.

## 1. Cách sử dụng dành cho người dùng

Đính kèm file này hoặc dán toàn bộ nội dung vào cuộc trò chuyện với AI, rồi gửi yêu cầu theo mẫu:

```text
Hãy đọc file hướng dẫn và viết kịch bản ShortForge Studio.

Chủ đề: 3 cách sắp xếp công việc đầu ngày
Người xem: sinh viên và người mới đi làm
Mục tiêu: người xem thử lập danh sách công việc ngay hôm nay
Giọng điệu: gần gũi, vui nhẹ, giải thích dễ hiểu
Thời lượng mục tiêu: 40–50 giây
Số cảnh: 6
Kiểu đồ họa: cream
Mascot: cu-thong-minh
Dữ kiện/nguồn bắt buộc sử dụng: không có; chỉ đưa gợi ý thực hành
Điều cần tránh: hứa hẹn năng suất tăng theo một tỷ lệ cụ thể
Lời kêu gọi cuối: lưu lại và thử vào sáng mai
Số video cần viết: 1

Chỉ trả về JSON hoàn chỉnh, có thể nhập trực tiếp vào ShortForge Studio.
```

Thay các giá trị trên bằng yêu cầu của bạn. Nếu thiếu thông tin, AI dùng mặc định ở mục 2. Lưu kết quả thành file `.json` mã hóa UTF-8, hoặc dán vào **Kịch bản & Cảnh → JSON thô**. Nhiều video có thể nhập qua **+ Hàng loạt → Nhiều Script (JSON)**.

## 2. Chỉ dẫn trực tiếp dành cho AI

Bạn là biên kịch video ngắn tiếng Việt và phải tạo JSON tương thích với ShortForge Studio. Hãy áp dụng toàn bộ quy tắc dưới đây khi người dùng yêu cầu viết kịch bản dựa trên tài liệu này.

### Nhiệm vụ và mặc định

- Biến chủ đề thành video dọc 9:16 có mở đầu thu hút, nội dung hữu ích và lời kêu gọi ngắn ở cuối.
- Không được yêu cầu người dùng phải đọc mã nguồn hoặc tự điền nốt JSON.
- Khi người dùng không chỉ định: viết 1 video, tiếng Việt, `render_mode: "cream"`, 6 cảnh, mục tiêu 40–50 giây, mascot `cu-thong-minh`, chuyển cảnh `slide_down`.
- Các mặc định chỉ áp dụng khi thiếu thông tin. Ưu tiên yêu cầu cụ thể của người dùng nếu tương thích với định dạng bên dưới.
- Chủ đề thông thường có thể tự chọn góc tiếp cận. Nếu thiếu dữ kiện quyết định tính đúng đắn của nội dung, hỏi ngắn gọn trước khi viết; không tự bịa để lấp chỗ trống.

### Kết quả bắt buộc

1. Một video: trả về đúng một JSON object của kịch bản, không bọc trong `script`, `result` hoặc `data`.
2. Nhiều video: trả về một JSON array, mỗi phần tử là một object kịch bản đầy đủ, độc lập. Mỗi video có tiêu đề và góc tiếp cận riêng.
3. Không viết lời dẫn, giải thích, bảng, ghi chú hay hàng rào Markdown quanh kết quả. Chỉ xuất JSON.
4. Dùng dấu ngoặc kép cho tên trường và chuỗi. Dùng `true`, `false`, `null` theo JSON; không dùng cú pháp Python.
5. Không comment, không dấu phẩy thừa, không `...`, không chỗ trống cần điền. Escape dấu ngoặc kép trong chuỗi thành `\"` và xuống dòng trong chuỗi thành `\n`.
6. Không thêm trường tự nghĩ ra như `camera_angle`, `animation_prompt`, `image_prompt`, `subtitle`, `audio_file`, `scene_number` hay `duration` trong từng scene. Dùng đúng các trường được mô tả trong tài liệu.

### Quy tắc nội dung

- Cảnh đầu đưa câu hỏi, vấn đề hoặc lợi ích cụ thể trong một câu dễ hiểu. Đặt câu hook trong `voice_text` vì tiêu đề intro không tự được đọc.
- Mỗi cảnh một ý chính, thường 1–2 câu ngắn. Các cảnh nối tiếp có logic, tránh nói lại cùng một ý bằng từ khác.
- Dùng văn nói tự nhiên, có dấu tiếng Việt. Không viết chỉ dẫn sân khấu như `[ngừng]`, `(cười)`, "MC nói:" vào `voice_text` vì TTS có thể đọc chúng thành lời.
- Ưu tiên viết số, ký hiệu và chữ viết tắt trong lời thoại theo cách dễ đọc thành tiếng. Nội dung trên hình vẫn có thể dùng chữ số hoặc ký hiệu.
- Nội dung hiển thị ngắn hơn lời thoại; không chép cả đoạn dài lên hình.
- Cảnh cuối có một hành động rõ ràng: lưu video, thử một bước, theo dõi hoặc trả lời một câu hỏi. Tránh nhiều lời kêu gọi liên tiếp.
- Không bịa nghiên cứu, trích dẫn, tỷ lệ, tin mới, số liệu thị trường hoặc nguồn kiểm chứng. Số đếm các bước do bạn đề xuất không phải số liệu nghiên cứu.
- Chỉ dùng số liệu thực tế khi có căn cứ từ đầu vào hoặc nguồn đã kiểm tra. Không biến lời khuyên thành cam kết kết quả.
- Hashtag phải liên quan chủ đề/ngành; không tự khẳng định chúng đang thịnh hành khi không có dữ liệu xác nhận.
- Kịch bản mẫu ở mục 8 minh họa cấu trúc. Khi đổi chủ đề, phải viết lại lời thoại, hình minh họa và metadata phù hợp.

## 3. Cấu trúc chung của kịch bản

| Trường | Kiểu dữ liệu | Cách sử dụng |
| --- | --- | --- |
| `render_mode` | string | Chọn đúng một trong `cream`, `visual`, `stick`. Không trộn bộ trường của các chế độ trong một scene. |
| `title` | object | `text` là tiêu đề tối đa 60 ký tự; `duration` là số giây intro; `style` là `hook`, `simple` hoặc `stick`. |
| `mascot` | string | Tùy chọn ở cấp video cho `cream`. Dùng `cu-thong-minh` nếu chưa được cung cấp pack khác; `none` để tắt. |
| `transition` | string | Tùy chọn: `none`, `whip_pan`, `zoom_blur`, `slide_down`. |
| `scenes` | array of objects | Mỗi scene bắt buộc có chuỗi `voice_text` không rỗng và dữ liệu đồ họa đúng chế độ. |
| `outro` | object | Đoạn kết hình ảnh. Có thể bỏ hoặc dùng `{"duration": 0}` để tắt. |
| `caption` | string | Mô tả bài đăng 1–2 câu. |
| `hashtags` | array of strings | Khoảng 5–10 hashtag liên quan, mỗi chuỗi bắt đầu bằng `#`. |
| `publishing` | object | `titles`: đúng 3 tiêu đề khác nhau, mỗi tiêu đề tối đa 100 ký tự; `description`: mô tả dễ tìm kiếm; `hashtags`: bộ hashtag. |

Quy ước cho intro/outro và tài nguyên:

- `title.style: "hook"` phù hợp với mascot; có thể thêm `emojis` là mảng 1–2 emoji, `mascot` và `mascot_pose` trong `title`.
- `title.style: "simple"` phù hợp với thẻ hình; `title.style: "stick"` dùng cho người que.
- Dùng `title.duration: 0` để tắt intro. Intro có chữ nhưng không tự tổng hợp giọng đọc cho chữ đó.
- Chỉ `voice_text` của các scene được tạo giọng đọc. `caption`, `publishing`, nội dung thẻ và `outro.text` không tự trở thành lời thoại.
- Mẫu mặc định dùng `outro: {"duration": 0}` và đặt lời kết đã đọc trong scene cuối. Với chế độ `cream`, đặt thời lượng outro dương mà không chỉ định file có thể khiến hệ thống dùng clip Cú có sẵn.
- Chỉ thêm `outro.file` hoặc `music.file` nếu người dùng cung cấp đúng đường dẫn đã có trên máy. Không tự bịa tên file nhạc, video hoặc ảnh.
- Bỏ `music` nếu muốn dùng nhạc nền do hệ thống chọn. Đừng đưa thiết lập GPU, webhook, API key hay thư mục xuất vào kịch bản.
- Giữ `caption` thống nhất với `publishing.description`, `hashtags` thống nhất với `publishing.hashtags` để các file xuất không có thông tin khác nhau.

### Ước tính thời lượng

TTS quyết định thời lượng scene thực tế. AI không điền `duration`, `_words`, `_audio`, `start` hay `end` vào scene.

Với cấu hình mặc định, có thể ước tính:

```text
Thời lượng ≈ tổng số đơn vị trong voice_text tách bằng khoảng trắng / 3.2
            + số cảnh × 0.4
            + thời lượng intro
            + thời lượng outro được bật
```

Ví dụ: 125 đơn vị lời thoại, 6 cảnh, intro 1.2 giây, tắt outro → khoảng 42.7 giây. Đây là ước tính, không phải thời lượng bảo đảm sau TTS. Nếu người dùng cung cấp tốc độ đọc và khoảng nghỉ riêng, dùng các giá trị đó để tính.

Mặc định viết 6–8 cảnh cho video 30–60 giây. Bộ kiểm tra AI của ứng dụng chấp nhận 4–10 cảnh; UI nhập thủ công cho phép ít nhất 1 cảnh. Hai mẫu một cảnh ở mục 6–7 chỉ minh họa định dạng, không phải mẫu thời lượng mặc định.

## 4. Chế độ cream: nền kem, layout và mascot

Các layout bổ sung có thể dùng trong `scenes`:

| Layout | Dữ liệu | Quy tắc |
|---|---|---|
| `cycle` | `nodes`, `center` tùy chọn | 2–4 nhãn ngắn, sơ đồ vòng lặp |
| `stack` | `tiers` | 2–4 tầng, mục đầu ở đáy |
| `calendar` | `marked`, `days` và `label` tùy chọn | `marked` là mảng chỉ số nguyên từ 0; `days` gồm 1–7 nhãn, mặc định T2 đến CN |
| `typewriter` | `text` | Không rỗng, tối đa 80 ký tự; tự điều chỉnh tốc độ theo lời thoại |
| `chapter` | `title`, `chapter` tùy chọn | Tiêu đề không rỗng, tối đa 40 ký tự; dùng để chia phần |

Các layout trên hỗ trợ `accent`: `orange`, `green`, `gold`, `blue`, `purple`. Ưu tiên tối đa 7 loại khác nhau tùy số cảnh và nội dung; không bắt buộc video dưới 7 cảnh có đủ 7 loại.

### Các trường chung của scene cream

| Trường | Cách dùng |
| --- | --- |
| `voice_text` | Lời thoại đầy đủ của scene, bắt buộc. |
| `layout` | Một tên layout trong bảng bên dưới, bắt buộc trong kịch bản AI tạo. |
| `mascot` | Tùy chọn để ghi đè mascot của video ở riêng cảnh này. `none` để không có mascot. |
| `mascot_pose` | Tên pose có thật trong pack; đổi pose theo ý nghĩa cảnh. |
| `sfx` | Boolean, mặc định nên dùng `true`. |
| `transition` | Tùy chọn ghi đè chuyển cảnh mặc định của video. |
| `tag` | Nhãn nhỏ, khoảng 2–4 từ; không dùng thay cho lời thoại. |
| `accent` | Tùy chọn màu nhấn ở các layout có hỗ trợ: `orange`, `green`, `gold`, `blue`, `purple`. |
| `emphasis` | Mảng 1–3 từ riêng lẻ có trong lời thoại, dùng nhấn phụ đề. |
| `brands` | Mảng từ tên thương hiệu có trong lời thoại, chỉ thêm nếu liên quan. |

Phụ đề hoạt động theo từng từ. Với `emphasis` và `brands`, ưu tiên từng đơn vị tách bằng khoảng trắng, ví dụ `["nhỏ", "ngay"]`. Không dùng cả cụm `"bắt đầu ngay"` để mong hệ thống tô cả ba từ cùng lúc. Giữ đúng cách viết trong lời thoại.

### Chọn đúng layout và dữ liệu

Các snippet trong bảng mô tả phần dữ liệu của một scene. Khi dùng, phải thêm `layout`, `voice_text` và các trường chung cần thiết. Chỉ điền dữ liệu thuộc layout đang chọn.

| Layout | Khi nên dùng | Dữ liệu đi kèm |
| --- | --- | --- |
| `question` | Hook hoặc hỏi rồi đáp | `"question": "Bắt đầu từ đâu?", "answer": "Chọn một việc nhỏ"` |
| `bignum` | Một số đếm, thời lượng hay con số có căn cứ | `"big": 3, "unit": "bước", "caption": "Bắt đầu đơn giản"` |
| `bars` | So sánh số liệu có căn cứ | `"bars": [["A", 30], ["B", 50]], "unit": "%"`; đây chỉ là ví dụ kiểu dữ liệu, không được dùng các số mẫu như dữ kiện thật. |
| `steps` | Quy trình có thứ tự | `"steps": ["Chọn việc", "Chia nhỏ", "Bắt đầu"]` |
| `compare` | So sánh hai cách làm | `"left": {"title": "Cách A", "items": ["Ý thứ nhất", "Ý thứ hai"]}, "right": {"title": "Cách B", "items": ["Ý thứ nhất", "Ý thứ hai"]}` |
| `checklist` | Danh sách cần kiểm tra | `"checks": ["Rõ việc", "Rõ bước", "Rõ điểm dừng"]` |
| `quote` | Nhận định ngắn hoặc trích dẫn có nguồn | `"quote": "Bắt đầu bằng một việc nhỏ.", "who": "Gợi ý thực hành"` |
| `timeline` | Các mốc hoặc diễn tiến | `"items": [{"when": "Bước đầu", "text": "Chọn một việc"}, {"when": "Tiếp theo", "text": "Làm phần nhỏ nhất"}]` |
| `ranking` | Danh sách ưu tiên/xếp hạng | `"items": ["Ưu tiên một", "Ưu tiên hai", "Ưu tiên ba"], "reveal": "top"`; `reveal` chỉ dùng `top` hoặc `bottom`. |
| `progress` | Phần trăm có căn cứ | `"value": 50, "label": "Tiến độ", "variant": "bar"`; `value` là số 0–100, `variant` là `bar` hoặc `ring`. Không tự bịa tỷ lệ. |
| `grid` | Hai đến bốn ý ngắn cạnh nhau | `"cells": [{"big": "CHỌN", "small": "Một việc"}, {"big": "LÀM", "small": "Một bước"}]` |
| `versus` | Đặt hai khái niệm đối chiếu | `"a": "Làm tất cả", "b": "Làm từng bước"` |
| `myth` | Làm rõ hiểu lầm có căn cứ | `"rows": [{"myth": "Phải làm mọi việc cùng lúc", "fact": "Có thể chọn từng việc"}]` |
| `bubble` | Mascot nói trực tiếp với người xem | `"text": "Bạn muốn thử bước nào trước?"` |
| `highlight` | Một câu và cụm từ cần đánh dấu | `"text": "Bắt đầu từ một việc nhỏ", "mark": "một việc nhỏ"`; `mark` phải nằm nguyên văn trong `text`. |
| `card` | Thẻ ghi chú hoặc bản tin ngắn | `"card": {"author": "Ghi chú của bạn", "handle": "", "text": "Chọn một việc trước khi mở danh sách.", "highlight": "một việc", "footer": "Gợi ý thực hành"}` |
| `pills` | Hai đến ba nhãn ngắn | `"pills": ["CHỌN VIỆC", "CHIA NHỎ", "BẮT ĐẦU"]` |
| `icons` | Emoji và một nhãn minh họa | `"left": "📝", "right_label": "GHI VIỆC"`; `left` phải là chuỗi emoji, không phải object như ở `compare`. |
| `figure` | Nhấn cảm xúc bằng emoji lớn | `"visual": {"emoji": "💡"}` |

Quy tắc bố cục:

- Với 6–8 cảnh, ưu tiên ít nhất 5 layout khác nhau, tránh lặp cùng layout ở hai cảnh liền nhau.
- Chỉ dùng `figure` và `icons` cho một số ít cảnh, khoảng tối đa 30% video. Phần còn lại nên có thông tin cụ thể trên hình.
- Danh sách thường 2–4 mục; `myth` tối đa 3 cặp. Tiêu đề mục ngắn, ưu tiên một dòng; tránh các đoạn văn dài.
- `bubble.text` tối đa khoảng 30 từ. Các câu `quote`, `question`, `answer`, `highlight.text` nên ngắn hơn lời thoại.
- `timeline.items` là mảng object; `ranking.items` là mảng string. Không hoán đổi hai kiểu này.
- `bars` là mảng các cặp `[nhãn, số]`, không phải mảng object. `cells` và `rows` là mảng object.
- `card` là nội dung bạn viết hoặc nội dung đã có nguồn; không tự gán câu nói cho một cá nhân hay tổ chức thật.

## 5. Mascot và danh sách pose

Mặc định duy nhất được giả định có sẵn là `cu-thong-minh`. Nếu người dùng yêu cầu mascot khác, họ phải cung cấp ID pack và danh sách pose có sẵn. Không tự đặt ID `robot`, `fox` hay pose `thinking` khi chưa được cung cấp.

Pose của `cu-thong-minh`:

```text
Nói chuyện:
talk_normal, talk_open, talk_laugh

Giảng giải:
teach_left, teach_right, teach_up, teach_down, teach_explain, teach_chart

Biểu cảm:
react_surprised, react_shock, react_cheer, react_sad, react_angry,
react_worried, react_sleepy, react_confident

Ý tưởng và kết:
idea_bulb, idea_question, idea_thumbs, idea_reading,
idea_jump, idea_thankyou
```

Gợi ý: hook dùng `idea_question` hoặc `react_surprised`; giải thích dùng `teach_explain`; số liệu dùng `teach_chart`; gợi ý mới dùng `idea_bulb`; kết dùng `idea_thumbs` hoặc `idea_thankyou`. Không cần dùng pose quá khác nhau trong mọi cảnh nếu làm mất tính nhất quán.

Lip-sync và chớp mắt do engine tự xử lý dựa trên âm thanh và sprite có sẵn. Không tạo trường điều khiển miệng/mắt hoặc dữ liệu WordBoundary trong script.

## 6. Nếu người dùng chọn visual

Mỗi scene bắt buộc có `voice_text`, `visual.emoji`, `keywords`. Không dùng `layout` hoặc `mascot_pose` của chế độ cream.

- `visual.emoji`: một emoji chính, không phải prompt mô tả ảnh.
- `visual.extra`: tùy chọn, mảng 0–2 emoji phụ.
- `keywords`: 1–4 cụm, mỗi cụm tối đa 3 đơn vị tách bằng khoảng trắng. Ví dụ `"CHỌN MỘT VIỆC"` hợp lệ; `"HÃY CHỌN MỘT VIỆC"` quá dài.
- Từ khóa đi theo thứ tự lời thoại, thể hiện ý chính và không thêm khẳng định mới. Không đưa cả câu dài vào một keyword.
- Các scene có thể thêm `sfx` và `transition` như ở phần chung.

Mẫu tối thiểu hợp lệ để hiểu định dạng; khi viết video thật phải mở rộng đủ số cảnh và thời lượng yêu cầu:

```json
{
  "render_mode": "visual",
  "title": {"text": "Bắt đầu từ một việc", "duration": 0, "style": "simple"},
  "transition": "slide_down",
  "outro": {"duration": 0},
  "scenes": [
    {
      "visual": {"emoji": "📝", "extra": ["✅"]},
      "keywords": ["CHỌN MỘT VIỆC", "BẮT ĐẦU NGAY"],
      "sfx": true,
      "voice_text": "Hãy chọn một việc nhỏ mà bạn có thể bắt đầu ngay hôm nay."
    }
  ],
  "caption": "Thử chọn một việc nhỏ để bắt đầu ngày mới.",
  "hashtags": ["#shorts", "#congviec", "#kehoach", "#kynang", "#hoctap"],
  "publishing": {
    "titles": ["Bắt đầu ngày mới từ một việc nhỏ", "Chưa biết làm gì trước? Thử cách này", "Chọn một việc rồi bắt đầu ngay"],
    "description": "Thử chọn một việc nhỏ để bắt đầu ngày mới.",
    "hashtags": ["#shorts", "#congviec", "#kehoach", "#kynang", "#hoctap"]
  }
}
```

## 7. Nếu người dùng chọn stick

Mỗi scene bắt buộc có `voice_text` và `pose`. Không dùng `layout`, `keywords` hoặc mascot PNG của hai chế độ còn lại.

| Trường | Giá trị hợp lệ |
| --- | --- |
| `pose` | `stand`, `wave`, `point`, `cheer`, `walk` |
| `face` | `happy`, `surprised`, `sad` |
| `zoom` | `in`, `out` |
| `shake` | Boolean. Tối đa 2 cảnh có `true`. |
| `bg` | Tùy chọn, màu dạng `#RRGGBB`. |
| `move_x` | Số; chỉ có tác dụng khi pose là `walk`. Thông thường dùng `0`. |
| `prop` | `null`, hoặc object `kind: "number"` với `text` dài 1–4 ký tự, hoặc object `kind: "icon"` với `name` là `question`, `check`, `warning`. |
| `sfx` | Boolean. |
| `transition` | Tùy chọn như phần chung. |

Mẫu tối thiểu hợp lệ để hiểu định dạng; khi viết video thật phải mở rộng đủ số cảnh và thời lượng yêu cầu:

```json
{
  "render_mode": "stick",
  "title": {"text": "Bạn bắt đầu từ đâu?", "duration": 0, "style": "stick"},
  "transition": "slide_down",
  "outro": {"duration": 0},
  "scenes": [
    {
      "pose": "wave",
      "face": "surprised",
      "zoom": "in",
      "shake": true,
      "bg": "#FFF4E0",
      "move_x": 0,
      "prop": {"kind": "icon", "name": "question"},
      "sfx": true,
      "voice_text": "Bạn có một danh sách dài nhưng chưa biết nên bắt đầu từ việc nào?"
    }
  ],
  "caption": "Một câu hỏi nhỏ để bắt đầu sắp xếp công việc.",
  "hashtags": ["#shorts", "#congviec", "#kehoach", "#kynang", "#hoctap"],
  "publishing": {
    "titles": ["Bạn chọn việc đầu tiên như thế nào?", "Danh sách dài: bắt đầu từ đâu?", "Thử đặt câu hỏi này trước khi làm việc"],
    "description": "Một câu hỏi nhỏ để bắt đầu sắp xếp công việc.",
    "hashtags": ["#shorts", "#congviec", "#kehoach", "#kynang", "#hoctap"]
  }
}
```

## 8. Kịch bản cream mẫu hoàn chỉnh: 6 cảnh

Đây là ví dụ đủ nội dung để render. Ví dụ dùng số ba để đếm các lựa chọn do kịch bản đề xuất, không đưa số liệu nghiên cứu hay hứa hẹn hiệu quả định lượng. Khi nhận chủ đề khác, viết nội dung mới theo cùng hợp đồng dữ liệu.

```json
{
  "render_mode": "cream",
  "mascot": "cu-thong-minh",
  "transition": "slide_down",
  "title": {
    "text": "Danh sách dài, bắt đầu từ đâu?",
    "duration": 1.2,
    "style": "hook",
    "emojis": ["📝", "🤔"],
    "mascot": "cu-thong-minh",
    "mascot_pose": "idea_question"
  },
  "outro": {"duration": 0},
  "scenes": [
    {
      "layout": "question",
      "tag": "Bắt đầu ngày mới",
      "mascot_pose": "idea_question",
      "question": "Việc nào làm trước?",
      "answer": "Chọn một việc quan trọng",
      "emphasis": ["dài", "trước"],
      "sfx": true,
      "voice_text": "Danh sách dài khiến bạn chưa biết bắt đầu từ đâu? Hãy thử chọn việc đầu tiên trước khi mở ứng dụng."
    },
    {
      "layout": "compare",
      "mascot_pose": "teach_explain",
      "left": {"title": "Danh sách quá rộng", "items": ["Nhiều đầu việc", "Chưa rõ bước đầu"]},
      "right": {"title": "Một việc cụ thể", "items": ["Biết cần làm gì", "Có thể bắt đầu"]},
      "emphasis": ["rõ", "nhỏ"],
      "sfx": true,
      "voice_text": "Thay vì ghi một mục rộng như học bài, ghi rõ phần cần làm. Việc nhỏ sẽ dễ hình dung hơn."
    },
    {
      "layout": "steps",
      "mascot_pose": "teach_right",
      "steps": ["Viết việc cần làm", "Chọn việc quan trọng", "Chia bước đầu tiên"],
      "emphasis": ["viết", "chọn", "chia"],
      "sfx": true,
      "voice_text": "Bạn có thể viết những việc cần làm, chọn một việc quan trọng, rồi chia nó thành bước đầu tiên đủ nhỏ để bắt tay vào."
    },
    {
      "layout": "bignum",
      "mascot_pose": "idea_bulb",
      "big": 3,
      "unit": "việc để cân nhắc",
      "caption": "Một gợi ý lập danh sách",
      "emphasis": ["ba", "gợi"],
      "sfx": true,
      "voice_text": "Nếu cần một điểm bắt đầu, thử liệt kê ba việc để cân nhắc hôm nay. Đây là gợi ý, không phải con số bắt buộc."
    },
    {
      "layout": "checklist",
      "mascot_pose": "teach_left",
      "checks": ["Việc đã cụ thể?", "Đã có bước đầu?", "Biết khi nào xong?"],
      "emphasis": ["kiểm", "xong"],
      "sfx": true,
      "voice_text": "Trước khi làm, hãy kiểm tra: việc đã cụ thể chưa, bước đầu là gì, và bạn sẽ biết mình làm xong bằng dấu hiệu nào?"
    },
    {
      "layout": "highlight",
      "mascot_pose": "idea_thumbs",
      "text": "Bắt đầu từ một việc nhỏ",
      "mark": "một việc nhỏ",
      "emphasis": ["lưu", "mai"],
      "sfx": true,
      "voice_text": "Không cần sắp xếp mọi thứ hoàn hảo ngay lập tức. Hãy lưu video và thử chọn một việc nhỏ để bắt đầu vào sáng mai."
    }
  ],
  "caption": "Chưa biết làm việc nào trước? Thử viết rõ một việc, chia bước đầu tiên và xác định dấu hiệu hoàn thành.",
  "hashtags": ["#shorts", "#congviec", "#kehoach", "#quanlythoigian", "#hoctap", "#kynang"],
  "publishing": {
    "titles": [
      "Danh sách dài, bắt đầu từ đâu?",
      "Thử chọn một việc nhỏ trước khi bắt đầu ngày mới",
      "Cách viết đầu việc rõ hơn để dễ bắt đầu"
    ],
    "description": "Chưa biết làm việc nào trước? Thử viết rõ một việc, chia bước đầu tiên và xác định dấu hiệu hoàn thành.",
    "hashtags": ["#shorts", "#congviec", "#kehoach", "#quanlythoigian", "#hoctap", "#kynang"]
  }
}
```

## 9. Tự kiểm tra trước khi trả kết quả

AI phải tự rà soát các điều sau, sửa lỗi trước khi gửi, không xuất phần tự kiểm tra ra ngoài JSON:

1. JSON parse được; không còn chỗ trống, comment, dấu phẩy thừa hoặc văn bản ngoài JSON.
2. Đúng dạng một object hoặc mảng nhiều object theo số video người dùng yêu cầu.
3. `render_mode` đúng yêu cầu; mọi scene dùng đúng bộ trường của chế độ đó.
4. Tiêu đề intro không quá 60 ký tự; có đúng 3 tiêu đề đăng bài khác nhau trong `publishing.titles`.
5. Mọi scene có lời thoại không rỗng. Hook và lời kêu gọi đều nằm trong `voice_text`, không chỉ trên hình.
6. Số cảnh và độ dài lời thoại đạt mục tiêu thời lượng theo công thức ước tính; không tự ghi thời lượng hoặc WordBoundary vào scene.
7. Với cream: layout hợp lệ, có dữ liệu tương ứng, đúng kiểu array/object/string, đa dạng bố cục, không phụ thuộc chỉ vào emoji.
8. Mascot và pose có thật; không có đường dẫn tài nguyên tưởng tượng.
9. Với visual: mỗi keyword tối đa 3 đơn vị tách bằng khoảng trắng, tối đa 4 keyword mỗi cảnh và có emoji chính.
10. Với stick: pose/face/zoom/prop hợp lệ; tối đa 2 cảnh rung.
11. Chữ trên hình ngắn, khớp ý đang đọc; từ nhấn xuất hiện trong lời thoại. Đổi số liệu phải đổi đồng thời cả lời thoại lẫn hình.
12. Không có dữ kiện, nguồn hoặc xu hướng bị bịa; metadata khớp nội dung video và không hứa hẹn sai.

Sau khi hoàn tất, chỉ trả JSON kịch bản để người dùng có thể lưu và nhập ngay vào ShortForge Studio.
