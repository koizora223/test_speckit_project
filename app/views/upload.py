"""
Upload page component for Image Library Management and Retrieval.

This page provides interface for uploading images to the library,
with file validation, progress tracking, and feedback.
"""

import sys
from pathlib import Path

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import tempfile
from typing import List, Dict, Any

from services.image_service import ImageService
from services.storage_service import StorageService
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions

logger = get_logger(__name__)


def show_upload_page():
    """Display the image upload page."""
    try:
        st.header("📤 Upload Images to Library")
        st.write("Upload images to build your searchable library. Supported formats: JPEG, PNG, GIF, WebP")

        # Initialize services
        config = get_config()
        image_service = ImageService()
        storage_service = StorageService()

        # Display upload statistics
        stats = storage_service.get_storage_info()
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Images", stats.get('file_count', 0))

        with col2:
            st.metric("Storage Used", f"{stats.get('size_mb', 0):.1f} MB")

        with col3:
            remaining_space = config.max_image_size_mb * 100 - stats.get('size_mb', 0)  # Rough estimate
            st.metric("Est. Remaining", f"{remaining_space:.1f} MB")

        st.markdown("---")

        # Upload configuration
        st.subheader("⚙️ Upload Options")

        col1, col2 = st.columns(2)

        with col1:
            selected_model = st.selectbox(
                "Computer Vision Model",
                options=config.get_all_models(),
                index=0 if config.default_model in config.get_all_models() else 0,
                help="Select the model to use for generating image embeddings"
            )

        with col2:
            max_size_mb = config.max_image_size_mb
            st.info(f"Max file size: {max_size_mb} MB")

        # Tags input
        tags_input = st.text_input(
            "Tags (optional)",
            placeholder="Enter comma-separated tags (e.g., nature, sunset, landscape)",
            help="Add tags to organize and search your images"
        )

        # Process tags
        tags = []
        if tags_input.strip():
            tags = [tag.strip() for tag in tags_input.split(',') if tag.strip()]

        if tags:
            st.write("📋 Tags to add:", ", ".join([f"`{tag}`" for tag in tags]))

        st.markdown("---")

        # File upload widget
        st.subheader("📁 Select Images")

        uploaded_files = st.file_uploader(
            "Choose images to upload",
            type=['jpg', 'jpeg', 'png', 'gif', 'webp'],
            accept_multiple_files=True,
            help="Select one or more images to upload to your library"
        )

        # Upload button
        upload_clicked = st.button(
            "🚀 Upload Images",
            type="primary",
            disabled=not uploaded_files,
            help="Upload selected images to the library"
        )

        if upload_clicked and uploaded_files:
            _process_uploaded_files(uploaded_files, selected_model, tags, image_service)

        st.markdown("---")

        # Recent uploads
        _show_recent_uploads(image_service)

    except Exception as e:
        logger.error(f"Upload page error: {e}")
        st.error(f"An error occurred: {e}")
        st.error("Please try again or check the application logs for details.")


@handle_exceptions(logger)
def _process_uploaded_files(uploaded_files: List, model: str, tags: List[str],
                           image_service: ImageService) -> None:
    """Process uploaded files and show results."""
    if not uploaded_files:
        st.warning("No files selected for upload.")
        return

    st.write(f"📤 Processing {len(uploaded_files)} file(s)...")

    # Create progress container
    progress_container = st.container()
    results_container = st.container()

    successful_uploads = []
    failed_uploads = []

    with progress_container:
        progress_bar = st.progress(0)
        status_text = st.empty()

        for i, uploaded_file in enumerate(uploaded_files):
            try:
                # Update progress
                progress = (i + 1) / len(uploaded_files)
                progress_bar.progress(progress)
                status_text.text(f"Processing {uploaded_file.name} ({i+1}/{len(uploaded_files)})...")

                # Process the upload
                result = image_service.process_upload(
                    filename=uploaded_file.name,
                    file_data=uploaded_file.read(),
                    mime_type=uploaded_file.type,
                    tags=tags,
                    model=model
                )

                successful_uploads.append({
                    'filename': uploaded_file.name,
                    'result': result
                })

                logger.info(f"Upload successful: {uploaded_file.name}")

            except Exception as e:
                failed_uploads.append({
                    'filename': uploaded_file.name,
                    'error': str(e)
                })
                logger.error(f"Upload failed for {uploaded_file.name}: {e}")

        # Complete progress
        progress_bar.progress(1.0)
        status_text.text("✅ Upload processing completed!")

    # Show results
    with results_container:
        st.markdown("### 📊 Upload Results")

        if successful_uploads:
            st.success(f"✅ Successfully uploaded {len(successful_uploads)} image(s):")

            for upload in successful_uploads:
                with st.expander(f"📸 {upload['filename']}"):
                    col1, col2 = st.columns(2)

                    with col1:
                        st.write("**Details:**")
                        st.write(f"- ID: `{upload['result']['id']}`")
                        st.write(f"- Size: {upload['result']['file_size']:,} bytes")
                        st.write(f"- Format: {upload['result']['mime_type']}")
                        st.write(f"- Dimensions: {upload['result']['width']} × {upload['result']['height']}")
                        st.write(f"- Model: {upload['result']['model_used']}")

                    with col2:
                        st.write("**Preview:**")
                        # Show thumbnail if available
                        if upload['result'].get('thumbnail_path'):
                            st.image(
                                upload['result']['thumbnail_path'],
                                caption=upload['filename'],
                                width=150
                            )
                        else:
                            st.info("📷 Thumbnail not available yet")

        if failed_uploads:
            st.error(f"❌ Failed to upload {len(failed_uploads)} image(s):")

            for upload in failed_uploads:
                with st.expander(f"⚠️ {upload['filename']}"):
                    st.error(f"**Error:** {upload['error']}")
                    st.write("Please check the file format, size, and try again.")

        # Summary
        st.markdown("---")
        total_files = len(uploaded_files)
        success_count = len(successful_uploads)
        failure_count = len(failed_uploads)

        if failure_count == 0:
            st.success(f"🎉 All {total_files} images uploaded successfully!")
        elif success_count > 0:
            st.warning(f"⚠️ {success_count}/{total_files} images uploaded successfully")
        else:
            st.error(f"💥 All {total_files} uploads failed")


def _show_recent_uploads(image_service: ImageService, limit: int = 5) -> None:
    """Show recent uploads in a sidebar or section."""
    st.subheader("🕐 Recent Uploads")

    try:
        # Get recent images
        recent_images = image_service.list_images(
            page=1,
            limit=limit,
            sort_field='upload_timestamp',
            order='desc'
        )

        images = recent_images.get('images', [])

        if not images:
            st.info("No images uploaded yet. Start by uploading some images above!")
            return

        # Display recent uploads
        for i, image in enumerate(images):
            col1, col2 = st.columns([1, 3])

            with col1:
                st.write(f"{i+1}.")

            with col2:
                # Create a compact display
                cols = st.columns([2, 1, 1])

                with cols[0]:
                    st.write(f"**{image['filename']}**")
                    st.caption(f"Uploaded: {image['upload_timestamp'][:19]}")

                with cols[1]:
                    st.write(f"{image['width']}×{image['height']}")

                with cols[2]:
                    if image.get('tags'):
                        tags_display = ", ".join(image['tags'][:2])
                        if len(image['tags']) > 2:
                            tags_display += f" +{len(image['tags'])-2}"
                        st.caption(f"📋 {tags_display}")

    except Exception as e:
        logger.error(f"Error showing recent uploads: {e}")
        st.error("Could not load recent uploads.")


def _validate_file_requirements() -> Dict[str, Any]:
    """Get file requirements from configuration."""
    config = get_config()

    return {
        'max_size_mb': config.max_image_size_mb,
        'supported_formats': config.supported_image_formats,
        'max_files_per_upload': 10  # Could be configurable
    }


def _format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def _show_upload_guidelines() -> None:
    """Display upload guidelines and best practices."""
    with st.expander("📖 Upload Guidelines"):
        st.markdown("""
        ### 📋 File Requirements
        - **Formats:** JPEG, PNG, GIF, WebP
        - **Max Size:** 50MB per file
        - **Max Files:** 10 files per upload batch

        ### 🏷️ Tags Best Practices
        - Use descriptive tags: `nature`, `sunset`, `portrait`
        - Separate with commas
        - Keep tags concise and relevant
        - Use consistent tagging for better search

        ### ⚡ Tips for Better Uploads
        - Use high-quality images for better search results
        - Organize with meaningful tags
        - Consider image orientation for search accuracy
        - Check file size before uploading
        """)


# Initialize page-specific session state
if 'upload_history' not in st.session_state:
    st.session_state.upload_history = []

if 'upload_settings' not in st.session_state:
    st.session_state.upload_settings = {
        'model': get_config().default_model,
        'tags': []
    }