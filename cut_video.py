import streamlit as st
from moviepy import VideoFileClip
import tempfile
from PIL import Image

st.title("🎬 Video Cutter with Frame Preview")

uploaded_file = st.file_uploader("Upload a video", type=["mp4", "mov", "avi"])

if uploaded_file is not None:
    # Save uploaded file to temp
    tfile = tempfile.NamedTemporaryFile(delete=False)
    tfile.write(uploaded_file.read())
    video_path = tfile.name

    clip = VideoFileClip(video_path)
    duration = clip.duration

    st.video(video_path)

    st.subheader("✂️ Cut Settings")
    start_time = st.slider("Start time (seconds)", 0.0, float(duration), 0.0)
    end_time = st.slider("End time (seconds)", 0.0, float(duration), min(10.0, duration))

    col1, col2 = st.columns(2)

    # Show preview frames
    with col1:
        st.markdown("**Start Frame Preview**")
        try:
            frame_start = clip.get_frame(start_time)
            st.image(Image.fromarray(frame_start), caption=f"Start @ {start_time:.2f}s")
        except Exception as e:
            st.warning("Cannot load start frame")

    with col2:
        st.markdown("**End Frame Preview**")
        try:
            frame_end = clip.get_frame(end_time)
            st.image(Image.fromarray(frame_end), caption=f"End @ {end_time:.2f}s")
        except Exception as e:
            st.warning("Cannot load end frame")

    if st.button("Cut Video"):
        if end_time <= start_time:
            st.error("End time must be greater than start time")
        else:
            with st.spinner("Processing..."):
                subclip = clip.subclipped(start_time, end_time)

                output_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
                output_path = output_file.name

                subclip.write_videofile(output_path, codec="libx264", audio_codec="aac")

                st.success("Done!")
                st.video(output_path)

                with open(output_path, "rb") as f:
                    st.download_button(
                        label="Download Cut Video",
                        data=f,
                        file_name="cut_video.mp4",
                        mime="video/mp4"
                    )

                subclip.close()

    clip.close()
