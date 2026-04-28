import streamlit as st
import os
import json
from shorts_generator.downloader import download_youtube
from shorts_generator.transcriber import transcribe
from shorts_generator.highlights import get_highlights
from shorts_generator.clipper import crop_clip, crop_highlights
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

st.set_page_config(page_title="AI YouTube Shorts Generator", page_icon="🎬")

st.title("🎬 AI YouTube Shorts Generator")
st.markdown("Generate engaging YouTube Shorts from long-form videos using AI.")

# Sidebar for configuration
with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("MuAPI API Key", value=os.getenv("MUAPI_API_KEY", ""), type="password")
    if api_key:
        os.environ["MUAPI_API_KEY"] = api_key

    num_clips = st.slider("Number of clips to generate", min_value=1, max_value=10, value=3)
    aspect_ratio = st.selectbox("Aspect Ratio", options=["9:16", "1:1", "16:9"], index=0)
    whisper_model = st.selectbox("Whisper Model", options=["tiny", "base", "small", "medium", "large"], index=1)
    download_format = st.selectbox("Download Resolution", options=["360", "480", "720", "1080"], index=2)
    language = st.text_input("Language (optional, e.g., 'en')", value="")

youtube_url = st.text_input("YouTube Video URL", placeholder="https://www.youtube.com/watch?v=...")

if st.button("Generate Shorts", disabled=not youtube_url):
    if not os.environ.get("MUAPI_API_KEY"):
        st.error("Please provide a MuAPI API Key in the sidebar.")
    else:
        try:
            progress_bar = st.progress(0)
            status_text = st.empty()

            # Step 1: Download
            status_text.text("Step 1/4: Downloading video...")
            progress_bar.progress(10)
            source_url = download_youtube(youtube_url, fmt=download_format)

            # Step 2: Transcribe
            status_text.text("Step 2/4: Transcribing audio (this may take a while)...")
            progress_bar.progress(30)
            lang_param = language if language else None
            transcript = transcribe(source_url, model_size=whisper_model, language=lang_param)

            # Step 3: Highlights
            status_text.text("Step 3/4: Analyzing transcript for highlights...")
            progress_bar.progress(60)
            highlights_result = get_highlights(transcript)
            all_highlights = highlights_result.get("highlights", [])

            if not all_highlights:
                st.error("No highlights found.")
            else:
                top = sorted(all_highlights, key=lambda h: int(h.get("score", 0)), reverse=True)[:num_clips]

                # Step 4: Cropping
                status_text.text(f"Step 4/4: Cropping {len(top)} clips...")
                shorts = []
                for i, h in enumerate(top):
                    status_text.text(f"Step 4/4: Cropping clip {i+1}/{len(top)}: {h.get('title')}...")
                    progress_bar.progress(70 + int((i / len(top)) * 30))
                    try:
                        url = crop_clip(source_url, h["start_time"], h["end_time"], aspect_ratio=aspect_ratio)
                        shorts.append({**h, "clip_url": url})
                    except Exception as e:
                        shorts.append({**h, "clip_url": None, "error": str(e)})

                progress_bar.progress(100)
                status_text.text("Done!")

                st.divider()
                st.header("Generated Shorts")

                for i, short in enumerate(shorts):
                    with st.expander(f"#{i+1}: {short.get('title')} (Score: {short.get('score')})", expanded=True):
                        col1, col2 = st.columns([1, 1])
                        with col1:
                            if short.get("clip_url"):
                                st.video(short["clip_url"])
                            else:
                                st.error(f"Failed to generate clip: {short.get('error')}")
                        with col2:
                            st.write(f"**Hook:** {short.get('hook_sentence')}")
                            st.write(f"**Reason:** {short.get('virality_reason')}")
                            st.write(f"**Time:** {short.get('start_time'):.1f}s - {short.get('end_time'):.1f}s")
                            if short.get("clip_url"):
                                st.markdown(f"[Download Clip]({short['clip_url']})")

                # Option to download JSON
                st.divider()
                result_json = {
                    "source_video_url": source_url,
                    "transcript": transcript,
                    "highlights": all_highlights,
                    "shorts": shorts
                }
                st.download_button(
                    label="Download Result JSON",
                    data=json.dumps(result_json, indent=2),
                    file_name="result.json",
                    mime="application/json"
                )

        except Exception as e:
            st.error(f"An error occurred: {e}")
            st.exception(e)
