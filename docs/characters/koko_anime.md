# 角色檔案：KoKo（2D 動漫版 · 日文配音線）

- **角色 ID**：`koko_anime`
- **所屬路線**：2D 動漫線（`mode: "anime"` / `lang: "ja-JP"`）
- **官方參照圖**：[assets/koko_char_ref.jpg](../../assets/koko_char_ref.jpg)（Modal：`/vol/voices/koko_char_ref.jpg`）
- **聲紋母檔**：`/vol/voices/koko_jp_v1_ref.wav` + `/vol/voices/koko_jp_v1_ref.txt`
- **口型精靈圖**：`/vol/voices/koko_mouth_sprites.npz`（Zero-GPU Kuchipaku v4）

---

## 1. 角色人設與個性調性

- **基本設定**：17 歲三花貓耳少女「可可（ココ / KoKo）」，住在一間充滿木質暖光與茶香的小屋／咖啡角落。
- **性格關鍵字**：溫暖療癒、好奇心旺盛、喜歡美食與節氣小故事、帶點天然小俏皮。
- **說話調性（日文配音）**：
  - 親切輕快的日常日語（偏向「ねえねえ、知ってる？」「〜なんだって！」「〜してみてね！」的治癒系番劇口吻）。
  - 語速自然不急促，句尾有溫柔笑意，避免誇張尖叫或過度幼童化。
  - **字幕原則**：日文配音搭配自然流暢的**繁體中文字幕**，保留台灣觀眾熟悉的節氣與食物名稱（如「尾牙」「刈包」「潤餅捲」）。

---

## 2. 外觀一致性鎖定（Visual Anchors）

1. **不對稱三花短髮（不可左右反轉）**：
   - 蓬鬆及肩鮑伯頭＋頭頂小呆毛（ahoge）。
   - **畫面左側**：暖橘棕色頭髮＋橘色貓耳。
   - **中央瀏海**：奶油白色。
   - **畫面右側**：深巧克力棕頭髮＋深棕貓耳。
   - 貓耳內側皆為淡粉柔毛。
2. **五官與尾巴**：
   - 暖琥珀金色眼眸、淡粉橘腮紅、柔和開朗笑容。
   - 白底橘斑、尾尖深棕的長三花貓尾。
3. **招牌冬季服裝**：
   - 米白寬鬆麻花粗針織毛衣、磚紅色流蘇針織圍巾、暖棕色百褶短裙、深棕及膝長襪、棕色樂福鞋。
4. **畫風演進備註**：
   - `ep01`–`ep05` 為早期明亮高飽和 Q 版賽璐璐風。
   - 自 `ep06_weya_anime` 起，全面升級為 **`koko_char_ref.jpg` 細膩手繪暖夕陽風格**（線條更柔和、光影更具日系劇場版日常感）。

---

## 3. 標準 Prompt 範本

### 說話鏡頭（以 `koko_char_ref.jpg` 送 `Qwen-Image-Edit` 鎖角色）
```text
Keep the exact same 2D anime calico cat-ear girl KoKo from the reference image (warm orange-ginger hair and ear on the left, creamy white center bangs with small ahoge, dark chocolate brown hair and ear on the right, warm golden-amber eyes, oversized cream cable-knit sweater, terracotta red knit scarf with fringe), preserving the soft hand-drawn ink outlines and warm golden-hour watercolor-anime aesthetic. [INSERT POSE, EXPRESSION, AND SCENE HERE]
```

### 2D 美食／空鏡（`Z-Image-Turbo`）
```text
warm golden-hour Japanese 2D anime food illustration, soft delicate hand-drawn ink outlines, gentle cel shading and watercolor warmth, Makoto Shinkai and Kyoto Animation inspired lighting, rising gentle steam, [INSERT FOOD AND TABLE SETTING HERE], no people, no hands, no text
```

### 說話鏡動畫與 Kuchipaku v4.1 黃金 SOP（已於 `ep06_weya_anime` 驗證通過）
1. **源頭防雙嘴**：所有 2D 說話鏡的 `video_prompt` **必須明確寫入 `mouth stays gently closed`**，避免 `Wan2.2-TI2V-5B` 自行大張嘴。
2. **禁止肉眼估座標**：先用 20px 像素網格精測每鏡 Frame 0 嘴部 `(x, y, w, h)`（誤差 ±1px），並將「抹除寬度」與「繪製嘴寬（上限 58px）」解耦。
3. **無縫膚色抹除**：一律使用 `cv2.INPAINT_TELEA` 邊界修復＋柔焦擴散＋餘弦羽化（取代線性平面，徹底杜絕腮紅上的白色光暈）。
4. **零漂移剛體追蹤**：使用 Frame-0 錨定的 `cv2.findTransformECC(MOTION_EUCLIDEAN)` 並取 `cv2.invertAffineTransform(warp)`，同步追蹤位移與歪頭旋轉角度。
