import os
import uuid
import wave
from flask import Flask, render_template, request, jsonify, send_file
from google import genai
from google.genai import types
from dotenv import load_dotenv
from pydub import AudioSegment
import tempfile

load_dotenv(override=True)

app = Flask(__name__)
AUDIO_FOLDER = os.path.join('static', 'audio')
if not os.path.exists(AUDIO_FOLDER):
    os.makedirs(AUDIO_FOLDER)

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY"),
)


def text_to_speech(text: str, voice: str = 'Zephyr') -> str | None:
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash-preview-tts",
            contents=f"Read aloud in a warm and friendly tone:\n{text}",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=voice,
                        )
                    )
                ),
            )
        )
        audio_data = response.candidates[0].content.parts[0].inline_data.data
        file_name = f"{uuid.uuid4()}.wav"
        file_path = os.path.join(AUDIO_FOLDER, file_name)

        with wave.open(file_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(audio_data)
        return file_path
    except Exception as e:
        print(f"生成語音時發生錯誤: {e}")
        return None

# --- 路由 (與之前相同) ---


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/generate-speech', methods=['POST'])
def generate_speech():
    data = request.get_json()
    text_to_convert = data.get('text')
    voice_selection = data.get('voice', 'Zephyr')

    if not text_to_convert:
        return jsonify({'error': '沒有提供文字'}), 400

    audio_file_path = text_to_speech(text_to_convert, voice_selection)

    if audio_file_path:
        audio_url = audio_file_path.replace('\\', '/')
        return jsonify({'audio_url': audio_url})
    else:
        return jsonify({'error': '無法生成語音'}), 500


@app.route('/generate-multiple-speech', methods=['POST'])
def generate_multiple_speech():
    data = request.get_json()
    speech_data = data.get('speech_data', [])

    if not speech_data or len(speech_data) == 0:
        return jsonify({'error': '沒有提供語音數據'}), 400

    audio_urls = []

    for item in speech_data:
        text = item.get('text', '').strip()
        voice = item.get('voice', 'Zephyr')

        if text:  # 只處理非空文字
            audio_file_path = text_to_speech(text, voice)
            if audio_file_path:
                audio_url = audio_file_path.replace('\\', '/')
                audio_urls.append(audio_url)
            else:
                audio_urls.append('error:無法生成語音')
        else:
            audio_urls.append('error:文字為空')

    return jsonify({'audio_urls': audio_urls})


def combine_wav_files_with_pydub(audio_files_with_intervals, output_path):
    """
    使用 pydub 合併 WAV 檔案
    audio_files_with_intervals: [(file_path, interval_seconds), ...]
    間隔邏輯：每個音頻的 interval_seconds 控制該音頻播放完後的間隔
    """
    combined_audio = None

    for i, (file_path, interval_seconds) in enumerate(audio_files_with_intervals):
        # 載入音頻檔案
        current_audio = AudioSegment.from_wav(file_path)

        if combined_audio is None:
            combined_audio = current_audio
        else:
            # 合併音頻
            combined_audio = combined_audio + current_audio

        # 添加間隔（在當前音頻後面，除了最後一個檔案）
        if i < len(audio_files_with_intervals) - 1 and interval_seconds > 0:
            # 生成靜音片段（pydub 使用毫秒）
            silence = AudioSegment.silent(
                duration=int(interval_seconds * 1000))
            combined_audio = combined_audio + silence

    # 匯出合併後的音頻
    combined_audio.export(output_path, format="wav")


@app.route('/export-combined-audio', methods=['POST'])
def export_combined_audio():
    try:
        data = request.get_json()
        audio_data = data.get('audio_data', [])

        if not audio_data or len(audio_data) == 0:
            return jsonify({'error': '沒有提供音頻數據'}), 400

        # 按照 segment_index 排序確保正確順序
        audio_data.sort(key=lambda x: x.get('segment_index', 0))

        # 準備音頻檔案列表
        audio_files_with_intervals = []

        for item in audio_data:
            audio_url = item.get('audio_url', '')
            interval_seconds = item.get('interval_seconds', 0)

            # 從 URL 提取檔案路徑
            if audio_url.startswith('http'):
                # 處理完整 URL (http://127.0.0.1:5000/static/audio/xxx.wav)
                url_parts = audio_url.split('/')
                # 找到 static/audio 部分
                if 'static' in url_parts and 'audio' in url_parts:
                    static_index = url_parts.index('static')
                    audio_path = '/'.join(url_parts[static_index:])
                else:
                    # 備用：取最後兩個部分
                    audio_path = '/'.join(url_parts[-2:])
            elif audio_url.startswith('/static/'):
                audio_path = audio_url[1:]  # 移除開頭的 /
            elif audio_url.startswith('static/'):
                audio_path = audio_url
            else:
                # 假設是相對路徑，添加 static/audio 前綴
                audio_path = f'static/audio/{os.path.basename(audio_url)}'

            full_audio_path = os.path.join(os.getcwd(), audio_path)

            # 檢查檔案是否存在
            if not os.path.exists(full_audio_path):
                return jsonify({'error': f'音頻檔案不存在: {audio_path}'}), 400

            audio_files_with_intervals.append(
                (full_audio_path, interval_seconds))

        if not audio_files_with_intervals:
            return jsonify({'error': '沒有成功載入任何音頻檔案'}), 400

        # 建立臨時檔案
        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as temp_file:
            temp_filename = temp_file.name

        # 合併音頻檔案
        combine_wav_files_with_pydub(audio_files_with_intervals, temp_filename)

        # 回傳檔案給用戶下載
        return send_file(
            temp_filename,
            as_attachment=True,
            download_name=f'合併音頻_{uuid.uuid4().hex[:8]}.wav',
            mimetype='audio/wav'
        )

    except Exception as e:
        print(f"匯出合併音頻時發生錯誤: {e}")
        return jsonify({'error': f'匯出失敗: {str(e)}'}), 500
    finally:
        # 清理臨時檔案（在後台執行，避免下載中斷）
        try:
            if 'temp_filename' in locals() and os.path.exists(temp_filename):
                # 延遲刪除，給下載時間
                import threading

                def delayed_cleanup():
                    import time
                    time.sleep(10)  # 等待10秒後刪除
                    try:
                        os.unlink(temp_filename)
                    except:
                        pass
                threading.Thread(target=delayed_cleanup).start()
        except:
            pass


if __name__ == '__main__':
    app.run(debug=True, port=5000)
