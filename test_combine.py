#!/usr/bin/env python3
"""
測試音頻合併功能
"""
import os
import tempfile
from pydub import AudioSegment


def test_combine_audio():
    """測試音頻合併功能"""

    # 選擇前三個音頻檔案進行測試
    audio_files = [
        'static/audio/06bceab9-543b-4ae9-9c68-cfbbce63a6d1.wav',
        'static/audio/09b3b563-3ba9-4951-917e-3e0ffb1de55b.wav',
        'static/audio/09fe5590-1d93-4c22-8dcf-9eeedb225da4.wav'
    ]

    # 檢查檔案是否存在
    for file_path in audio_files:
        if not os.path.exists(file_path):
            print(f"音頻檔案不存在: {file_path}")
            return False

    print("開始測試音頻合併...")

    # 準備合併參數 (檔案路徑, 間隔秒數)
    audio_files_with_intervals = [
        (audio_files[0], 1.0),  # 第一個檔案，後面間隔1秒
        (audio_files[1], 0.5),  # 第二個檔案，後面間隔0.5秒
        (audio_files[2], 0.0)   # 第三個檔案，無間隔
    ]

    combined_audio = None

    for i, (file_path, interval_seconds) in enumerate(audio_files_with_intervals):
        print(f"載入音頻檔案 {i+1}: {os.path.basename(file_path)}")

        # 載入音頻檔案
        current_audio = AudioSegment.from_wav(file_path)
        print(f"  - 長度: {len(current_audio)}ms")

        if combined_audio is None:
            combined_audio = current_audio
        else:
            # 添加間隔（如果需要）
            if interval_seconds > 0:
                print(f"  - 添加 {interval_seconds} 秒間隔")
                # 生成靜音片段（pydub 使用毫秒）
                silence = AudioSegment.silent(
                    duration=int(interval_seconds * 1000))
                combined_audio = combined_audio + silence

            # 合併音頻
            combined_audio = combined_audio + current_audio

    print(f"合併完成！總長度: {len(combined_audio)}ms")

    # 匯出到臨時檔案
    with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as temp_file:
        temp_filename = temp_file.name

    print(f"匯出到: {temp_filename}")
    combined_audio.export(temp_filename, format="wav")

    # 檢查匯出的檔案
    if os.path.exists(temp_filename):
        file_size = os.path.getsize(temp_filename)
        print(f"匯出成功！檔案大小: {file_size} bytes")

        # 驗證匯出的檔案能否被重新載入
        try:
            test_audio = AudioSegment.from_wav(temp_filename)
            print(f"驗證成功！匯出檔案長度: {len(test_audio)}ms")
        except Exception as e:
            print(f"驗證失敗: {e}")
            return False

        # 清理臨時檔案
        os.unlink(temp_filename)
        print("臨時檔案已清理")

        return True
    else:
        print("匯出失敗！")
        return False


if __name__ == "__main__":
    success = test_combine_audio()
    if success:
        print("\n✅ 音頻合併功能測試通過！")
    else:
        print("\n❌ 音頻合併功能測試失敗！")
