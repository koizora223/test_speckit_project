"""
Image uploader component for Image Library Management and Retrieval.

This component provides reusable image upload functionality with
drag-and-drop, validation, and progress tracking.
"""

import streamlit as st
import base64
import io
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from PIL import Image as PILImage

from app.utils.config import get_config
from app.utils.logging import get_logger, handle_exceptions

logger = get_logger(__name__)


class ImageUploaderComponent:
    """Reusable image uploader component."""

    def __init__(self):
        """Initialize image uploader component."""
        self.config = get_config()

    def show_uploader(self, key: str = "uploader", accept_multiple: bool = True,
                    help_text: str = None, max_files: int = None) -> List[Dict[str, Any]]:
        """Display image upload widget."""
        if help_text is None:
            help_text = f"""
            **Supported Formats:** {', '.join(self.config.supported_image_formats).upper()}
            **Max File Size:** {self.config.max_image_size_mb} MB
            **Max Files:** {max_files or 'no limit'}
            """

        # File uploader widget
        uploaded_files = st.file_uploader(
            label="📁 Choose Images",
            type=self.config.supported_image_formats,
            accept_multiple_files=accept_multiple,
            key=key,
            help=help_text
        )

        if max_files and uploaded_files and len(uploaded_files) > max_files:
            st.warning(f"⚠️ Too many files selected. Maximum {max_files} files allowed.")
            return []

        if uploaded_files:
            # Pre-validate uploaded files
            validated_files = self._validate_uploaded_files(uploaded_files)

            if len(validated_files) != len(uploaded_files):
                st.warning(f"⚠️ {len(uploaded_files) - len(validated_files)} file(s) were filtered out due to validation errors.")

            return validated_files

        return []

    def show_upload_preview(self, files: List[Dict[str, Any]]) -> None:
        """Show preview of files to be uploaded."""
        if not files:
            return

        st.subheader("📋 Upload Preview")

        # Summary stats
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Files", len(files))

        with col2:
            total_size = sum(f['size'] for f in files)
            st.metric("Total Size", self._format_file_size(total_size))

        with col3:
            unique_formats = len(set(f['mime_type'].split('/')[0] for f in files))
            st.metric("Formats", unique_formats)

        # File list
        for i, file_info in enumerate(files):
            with st.expander(f"📸 {i+1}. {file_info['filename']}"):
                col1, col2 = st.columns([2, 1])

                with col1:
                    st.write("**File Information:**")
                    st.write(f"- Name: `{file_info['filename']}`")
                    st.write(f"- Size: {self._format_file_size(file_info['size'])}")
                    st.write(f"- Type: `{file_info['mime_type']}`")

                    if 'dimensions' in file_info:
                        st.write(f"- Dimensions: {file_info['dimensions'][0]} × {file_info['dimensions'][1]}")

                with col2:
                    st.write("**Preview:**")
                    try:
                        # Show mini preview
                        if file_info.get('preview_data'):
                            st.image(
                                file_info['preview_data'],
                                caption=f"Preview of {file_info['filename']}",
                                width=100
                            )
                        else:
                            st.info("📷 Preview unavailable")
                    except Exception as e:
                        logger.warning(f"Preview generation failed for {file_info['filename']}: {e}")
                        st.info("📷 Preview unavailable")

                # Validation status
                if file_info.get('validation_errors'):
                    st.error("**Validation Errors:**")
                    for error in file_info['validation_errors']:
                        st.write(f"- ❌ {error}")

    def show_progress_tracker(self, total_files: int) -> object:
        """Show progress tracker for upload operations."""
        progress_container = st.container()
        status_container = st.container()

        class ProgressTracker:
            def __init__(self):
                self.processed = 0
                self.failed = 0
                self.current_file = ""
                self.errors = []

            def update_progress(self, filename: str, success: bool, error: str = None):
                """Update progress tracking."""
                self.processed += 1
                self.current_file = filename

                if success:
                    status_container.success(f"✅ {filename}")
                else:
                    self.failed += 1
                    self.errors.append(f"{filename}: {error}")
                    status_container.error(f"❌ {filename}")

                # Update progress bar
                progress = self.processed / total_files
                progress_container.progress(progress, text=f"Processing {self.processed}/{total_files} files...")

            def get_summary(self) -> Dict[str, Any]:
                """Get upload summary."""
                return {
                    'total': total_files,
                    'processed': self.processed,
                    'successful': self.processed - self.failed,
                    'failed': self.failed,
                    'errors': self.errors,
                    'success_rate': ((self.processed - self.failed) / self.processed * 100) if self.processed > 0 else 0
                }

            def complete(self):
                """Mark upload as complete."""
                progress_container.progress(1.0, text="✅ Upload completed!")
                status_container.success(f"All {total_files} files processed!")

        return ProgressTracker()

    def show_batch_upload_controls(self, max_batch_size: int = None) -> Dict[str, Any]:
        """Show batch upload controls and options."""
        if max_batch_size is None:
            max_batch_size = 10

        st.subheader("⚙️ Upload Options")

        # Batch size control
        col1, col2 = st.columns(2)

        with col1:
            batch_size = st.slider(
                "Batch Size:",
                min_value=1,
                max_value=max_batch_size,
                value=min(5, max_batch_size),
                help="Number of files to process in parallel"
            )

        with col2:
            parallel_uploads = st.checkbox(
                "Enable Parallel Uploads",
                value=True,
                help="Process multiple files simultaneously (may affect performance)"
            )

        # Model selection
        st.subheader("🤖 Model Configuration")
        model_options = self.config.get_all_models()
        selected_model = st.selectbox(
            "Computer Vision Model:",
            options=model_options,
            index=0 if self.config.default_model in model_options else 0,
            help="Select model for embedding generation"
        )

        # Tags configuration
        st.subheader("🏷️ Tag Configuration")
        col1, col2 = st.columns(2)

        with col1:
            auto_tag = st.checkbox(
                "Auto-generate tags from content",
                value=False,
                help="Automatically generate tags based on image content (AI-powered)"
            )

        with col2:
            tag_prefix = st.text_input(
                "Tag Prefix (optional):",
                placeholder="e.g., project1_",
                help="Add prefix to all auto-generated tags"
            )

        # Common tags
        common_tags = st.multiselect(
            "Common Tags (click to add):",
            options=['nature', 'portrait', 'landscape', 'sunset', 'urban', 'abstract', 'people', 'animals', 'food'],
            help="Select common tags to apply to all uploads"
        )

        return {
            'batch_size': batch_size,
            'parallel_uploads': parallel_uploads,
            'selected_model': selected_model,
            'auto_tag': auto_tag,
            'tag_prefix': tag_prefix,
            'common_tags': common_tags
        }

    @handle_exceptions(logger)
    def _validate_uploaded_files(self, uploaded_files) -> List[Dict[str, Any]]:
        """Validate uploaded files and return valid ones."""
        validated_files = []

        for uploaded_file in uploaded_files:
            try:
                # Basic validation
                validation_result = self._validate_single_file(uploaded_file)
                validated_files.append(validation_result)

            except Exception as e:
                logger.error(f"Validation failed for {uploaded_file.name}: {e}")
                validated_files.append({
                    'filename': uploaded_file.name,
                    'data': uploaded_file.read(),
                    'mime_type': uploaded_file.type,
                    'size': 0,
                    'validation_errors': [f"Validation error: {str(e)}"]
                })

        return validated_files

    @handle_exceptions(logger)
    def _validate_single_file(self, uploaded_file) -> Dict[str, Any]:
        """Validate a single uploaded file."""
        filename = uploaded_file.name
        file_data = uploaded_file.read()
        file_size = len(file_data)
        mime_type = uploaded_file.type or 'image/jpeg'

        validation_errors = []

        # Size validation
        if file_size > self.config.max_image_size_mb * 1024 * 1024:
            validation_errors.append(f"File too large: {self._format_file_size(file_size)} > {self.config.max_image_size_mb}MB")

        # Format validation
        if not self.config.is_supported_format(mime_type):
            validation_errors.append(f"Unsupported format: {mime_type}")

        # Basic image validation
        try:
            # Try to open with PIL to verify it's a valid image
            img = PILImage.open(io.BytesIO(file_data))
            dimensions = img.size

            return {
                'filename': filename,
                'data': file_data,
                'mime_type': mime_type,
                'size': file_size,
                'dimensions': dimensions,
                'validation_errors': validation_errors,
                'preview_data': self._generate_preview_image(file_data, img, dimensions)
            }

        except Exception as e:
            validation_errors.append(f"Invalid image file: {str(e)}")
            return {
                'filename': filename,
                'data': file_data,
                'mime_type': mime_type,
                'size': file_size,
                'validation_errors': validation_errors,
                'preview_data': None
            }

    @handle_exceptions(logger)
    def _generate_preview_image(self, file_data: bytes, img: PILImage.Image, dimensions: Tuple[int, int]) -> Optional[str]:
        """Generate preview image for display."""
        try:
            # Create a small thumbnail for preview
            preview_size = min(200, max(dimensions))
            img_copy = img.copy()

            # Resize for preview
            img_copy.thumbnail((preview_size, preview_size), PILImage.Resampling.LANCZOS)

            # Convert to base64 for Streamlit
            buffer = io.BytesIO()
            img_copy.save(buffer, format='JPEG', quality=85)
            buffer.seek(0)

            # Encode to base64
            preview_base64 = base64.b64encode(buffer.read()).decode()
            return f"data:image/jpeg;base64,{preview_base64}"

        except Exception as e:
            logger.warning(f"Preview generation failed: {e}")
            return None

    def _format_file_size(self, size_bytes: int) -> str:
        """Format file size in human readable format."""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f} MB"

    def show_file_requirements(self) -> None:
        """Display file requirements and guidelines."""
        with st.expander("📋 File Requirements"):
            st.markdown(f"""
            ### 📄 File Specifications
            - **Supported Formats:** {', '.join(self.config.supported_image_formats).upper()}
            - **Maximum File Size:** {self.config.max_image_size_mb} MB per file
            - **Maximum Uploads:** 10 files per batch

            ### 🖼️ Image Recommendations
            - **Minimum Resolution:** 100×100 pixels
            - **Recommended Quality:** High quality for better search results
            - **File Naming:** Use descriptive filenames (avoid special characters)
            - **Color Space:** RGB or RGBA format preferred

            ### ⚡ Upload Tips
            - Use a stable internet connection for large uploads
            - Organize files before uploading for better tagging
            - Consider image orientation for consistent results
            - Batch upload similar images for efficient processing
            """)

    def get_upload_summary_stats(self, files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get summary statistics for upload batch."""
        if not files:
            return {'total_files': 0, 'total_size': 0}

        total_size = sum(f['size'] for f in files)
        total_files = len(files)

        format_counts = {}
        for file_info in files:
            mime_type = file_info['mime_type'].split('/')[0]
            format_counts[mime_type] = format_counts.get(mime_type, 0) + 1

        avg_size = total_size / total_files if total_files > 0 else 0
        largest_file = max(files, key=lambda f: f['size'])
        smallest_file = min(files, key=lambda f: f['size'])

        return {
            'total_files': total_files,
            'total_size': total_size,
            'avg_size': avg_size,
            'largest_file': largest_file,
            'smallest_file': smallest_file,
            'format_counts': format_counts
        }


# Create global instance
uploader = ImageUploaderComponent()


def show_image_uploader(key: str = "uploader", accept_multiple: bool = True,
                      help_text: str = None, max_files: int = None) -> List[Dict[str, Any]]:
    """Convenience function to show image uploader."""
    return uploader.show_uploader(key, accept_multiple, help_text, max_files)


def show_upload_preview(files: List[Dict[str, Any]]) -> None:
    """Convenience function to show upload preview."""
    uploader.show_upload_preview(files)


def show_progress_tracker(total_files: int):
    """Convenience function to show progress tracker."""
    return uploader.show_progress_tracker(total_files)


def show_batch_upload_controls(max_batch_size: int = None) -> Dict[str, Any]:
    """Convenience function to show batch upload controls."""
    return uploader.show_batch_upload_controls(max_batch_size)


def show_file_requirements() -> None:
    """Convenience function to show file requirements."""
    uploader.show_file_requirements()


def get_upload_summary_stats(files: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Convenience function to get upload summary statistics."""
    return uploader.get_upload_summary_stats(files)