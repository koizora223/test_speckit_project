"""
Library page component for Image Library Management and Retrieval.

This page provides interface for browsing, searching, and managing
the uploaded image library with filtering and pagination.
"""

import sys
from pathlib import Path

# Add app directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import base64
from typing import List, Dict, Any, Optional
from datetime import datetime

from services.image_service import ImageService
from utils.config import get_config
from utils.logging import get_logger, handle_exceptions

logger = get_logger(__name__)


def show_library_page():
    """Display the image library page."""
    try:
        st.header("📚 Image Library")
        st.write("Browse and manage your uploaded image library.")

        # Initialize services
        image_service = ImageService()
        config = get_config()

        # Display library statistics
        stats = image_service.get_statistics()
        _show_library_stats(stats)

        st.markdown("---")

        # Search and filter controls
        search_query, filters, sort_options = _show_search_controls(stats)

        st.markdown("---")

        # Load and display images
        page = st.session_state.get('library_page', 1)
        images_data = image_service.list_images(
            page=page,
            limit=12,  # Show 12 images per page
            sort_field=sort_options['field'],
            order=sort_options['order'],
            search=search_query if search_query.strip() else None,
            tags=filters.get('selected_tags') if filters.get('selected_tags') else None
        )

        images = images_data.get('images', [])
        pagination = images_data.get('pagination', {})

        if images:
            _show_images_grid(images)
            _show_pagination(pagination)
        else:
            st.info("🔍 No images found matching your criteria.")

            # Check if this is because the library is completely empty
            if not search_query and not any(filters.values()):
                st.write("**Your library is empty. Get started by:**")

                col1, col2 = st.columns(2)

                with col1:
                    if st.button("📤 Upload Images", help="Go to upload page to add images to your library"):
                        st.session_state.page = 'Upload'
                        st.rerun()

                with col2:
                    if st.button("🔍 Search Images", help="Check the search page for similar image functionality"):
                        st.session_state.page = 'Search'
                        st.rerun()

                st.markdown("""
                **💡 Tips for getting started:**
                - Upload images in common formats (JPEG, PNG, GIF, WebP)
                - Add descriptive tags to help organize and find images later
                - Use high-quality images for better search results
                """)

        st.markdown("---")

        # Bulk actions
        _show_bulk_actions(image_service, images)

    except Exception as e:
        logger.error(f"Library page error: {e}")
        st.error(f"An error occurred: {e}")
        st.error("Please try again or check the application logs for details.")


def _show_library_stats(stats: Dict[str, Any]) -> None:
    """Display library statistics."""
    st.subheader("📊 Library Statistics")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Images", stats.get('total_images', 0))

    with col2:
        st.metric("Storage Used", f"{stats.get('total_storage_mb', 0):.1f} MB")

    with col3:
        format_counts = stats.get('format_counts', {})
        st.metric("Formats", len(format_counts))

    with col4:
        model_counts = stats.get('model_counts', {})
        st.metric("Models Used", len(model_counts))

    # Format breakdown
    if stats.get('format_counts'):
        st.write("**📸 Images by Format:**")
        format_cols = st.columns(len(stats['format_counts']) if len(stats['format_counts']) <= 4 else 4)

        for i, (format_type, count) in enumerate(stats['format_counts'].items()):
            col_idx = i % len(format_cols)
            with format_cols[col_idx]:
                st.metric(f"{format_type.upper()}", count)

    # Model breakdown
    if stats.get('model_counts'):
        st.write("**🤖 Images by Model:**")
        model_cols = st.columns(len(stats['model_counts']) if len(stats['model_counts']) <= 4 else 4)

        for i, (model_name, count) in enumerate(stats['model_counts'].items()):
            col_idx = i % len(model_cols)
            with model_cols[col_idx]:
                st.metric(model_name.upper(), count)


def _show_search_controls(stats: Dict[str, Any]) -> tuple[str, Dict[str, Any], Dict[str, str]]:
    """Show search and filter controls."""
    st.subheader("🔍 Search & Filter")

    # Search input
    search_query = st.text_input(
        "Search by filename...",
        placeholder="Enter filename to search...",
        help="Search images by filename (case-insensitive)"
    )

    col1, col2 = st.columns(2)

    with col1:
        # Sort options
        sort_field = st.selectbox(
            "Sort by:",
            options=['upload_timestamp', 'filename', 'file_size'],
            format_func=lambda x: {
                'upload_timestamp': 'Upload Time',
                'filename': 'Filename',
                'file_size': 'File Size'
            }[x],
            index=0,
            help="Choose how to sort the images"
        )

    with col2:
        # Sort order
        sort_order = st.radio(
            "Order:",
            options=['desc', 'asc'],
            format_func=lambda x: '↓ Newest First' if x == 'desc' else '↑ Oldest First',
            index=0,
            help="Choose sort order"
        )

    # Filters
    filters = {}

    # Tag filtering
    if stats.get('format_counts'):
        all_tags = set()
        # This would need to be implemented to get all tags from images
        # For now, show common tags
        common_tags = ['nature', 'portrait', 'landscape', 'sunset', 'urban', 'abstract']

        if st.checkbox("🏷️ Filter by tags"):
            selected_tags = st.multiselect(
                "Select tags:",
                options=common_tags,
                default=[],
                help="Choose tags to filter images"
            )
            filters['selected_tags'] = selected_tags

    # Format filtering
    if stats.get('format_counts'):
        if st.checkbox("📸 Filter by format"):
            selected_formats = st.multiselect(
                "Select formats:",
                options=list(stats['format_counts'].keys()),
                default=list(stats['format_counts'].keys()),
                help="Choose image formats to display"
            )
            filters['selected_formats'] = selected_formats

    return search_query, filters, {'field': sort_field, 'order': sort_order}


def _show_images_grid(images: List[Dict[str, Any]]) -> None:
    """Display images in a responsive grid."""
    if not images:
        return

    st.write(f"🖼️ Showing {len(images)} images:")

    # Create grid layout (3 columns)
    cols = st.columns(3)

    for i, image in enumerate(images):
        col_idx = i % 3
        with cols[col_idx]:
            with st.container():
                # Image display
                if image.get('thumbnail_path'):
                    # Try to show thumbnail
                    try:
                        thumbnail_path = Path(image['thumbnail_path'])
                        if thumbnail_path.exists():
                            st.image(str(thumbnail_path), caption=image['filename'], use_container_width=True)
                        else:
                            st.info(f"📷 {image['filename']}\n(Thumbnail not available)")
                    except Exception:
                        st.info(f"📷 {image['filename']}\n(Thumbnail error)")
                else:
                    st.info(f"📷 {image['filename']}\n(No thumbnail)")

                # Image details in expander
                with st.expander(f"ℹ️ Details"):
                    col1, col2 = st.columns(2)

                    with col1:
                        st.write("**📋 Information:**")
                        st.write(f"- **ID:** `{image['id'][:8]}...`")
                        st.write(f"- **Name:** {image['filename']}")
                        st.write(f"- **Size:** {image['file_size']:,} bytes")
                        st.write(f"- **Format:** {image['mime_type'].upper()}")
                        st.write(f"- **Dimensions:** {image['width']} × {image['height']}")
                        st.write(f"- **Model:** {image['model_used'].upper()}")
                        st.write(f"- **Uploaded:** {image['upload_timestamp'][:19]}")

                    with col2:
                        st.write("**🏷️ Tags:**")
                        if image.get('tags'):
                            for tag in image['tags']:
                                st.write(f"- `{tag}`")
                        else:
                            st.write("No tags")

                        # Actions
                        st.write("**🔧 Actions:**")
                        if st.button(f"🗑️ Delete", key=f"delete_{image['id']}"):
                            _handle_delete_image(image['id'])

                        if st.button(f"🔍 Find Similar", key=f"search_{image['id']}"):
                            st.session_state.query_image_id = image['id']
                            st.session_state.page = 'Search'
                            st.rerun()

                st.divider()


def _show_pagination(pagination: Dict[str, Any]) -> None:
    """Show pagination controls."""
    current_page = pagination.get('page', 1)
    total_pages = pagination.get('total_pages', 1)
    total_items = pagination.get('total', 0)

    if total_pages <= 1:
        return

    st.write(f"📄 Page {current_page} of {total_pages} (Total: {total_items} images)")

    col1, col2, col3 = st.columns([1, 2, 1])

    with col1:
        if current_page > 1:
            if st.button("⬅️ Previous", key="prev_page"):
                st.session_state.library_page = current_page - 1
                st.rerun()

    with col2:
        # Page number input
        page_options = list(range(1, total_pages + 1))
        selected_page = st.selectbox(
            "Jump to page:",
            options=page_options,
            index=current_page - 1,
            format_func=lambda x: f"Page {x}"
        )

        if selected_page != current_page:
            st.session_state.library_page = selected_page
            st.rerun()

    with col3:
        if current_page < total_pages:
            if st.button("⬇️ Next", key="next_page"):
                st.session_state.library_page = current_page + 1
                st.rerun()


def _show_bulk_actions(image_service: ImageService, images: List[Dict[str, Any]]) -> None:
    """Show bulk action controls."""
    if not images:
        return

    st.subheader("🔧 Bulk Actions")

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("🗑️ Delete All Visible", type="secondary"):
            _handle_bulk_delete(image_service, [img['id'] for img in images])

    with col2:
        if st.button("🔄 Regenerate Thumbnails", type="secondary"):
            st.info("Thumbnail regeneration not yet implemented")

    with col3:
        if st.button("📊 Export Metadata", type="secondary"):
            _handle_export_metadata(images)


@handle_exceptions(logger)
def _handle_delete_image(image_id: str) -> None:
    """Handle single image deletion."""
    try:
        image_service = ImageService()
        success = image_service.delete_image(image_id)

        if success:
            st.success("✅ Image deleted successfully!")
            st.rerun()
        else:
            st.error("❌ Failed to delete image")

    except Exception as e:
        st.error(f"Error deleting image: {e}")


@handle_exceptions(logger)
def _handle_bulk_delete(image_service: ImageService, image_ids: List[str]) -> None:
    """Handle bulk image deletion."""
    if not image_ids:
        return

    st.warning(f"Deleting {len(image_ids)} images...")

    deleted_count = 0
    failed_count = 0

    for image_id in image_ids:
        try:
            if image_service.delete_image(image_id):
                deleted_count += 1
            else:
                failed_count += 1
        except Exception as e:
            logger.error(f"Failed to delete image {image_id}: {e}")
            failed_count += 1

    if deleted_count > 0:
        st.success(f"✅ Deleted {deleted_count} images successfully")
    if failed_count > 0:
        st.error(f"❌ Failed to delete {failed_count} images")

    if deleted_count > 0:
        st.rerun()


def _handle_export_metadata(images: List[Dict[str, Any]]) -> None:
    """Handle metadata export."""
    if not images:
        return

    # Convert to CSV format
    import csv
    import io

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        'ID', 'Filename', 'File Size', 'MIME Type', 'Width', 'Height',
        'Upload Timestamp', 'Model Used', 'Tags'
    ])

    # Data rows
    for image in images:
        writer.writerow([
            image.get('id', ''),
            image.get('filename', ''),
            image.get('file_size', ''),
            image.get('mime_type', ''),
            image.get('width', ''),
            image.get('height', ''),
            image.get('upload_timestamp', ''),
            image.get('model_used', ''),
            ','.join(image.get('tags', []))
        ])

    # Create download button
    csv_data = output.getvalue()
    st.download_button(
        label="📥 Download Metadata (CSV)",
        data=csv_data,
        file_name=f"image_library_metadata_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv"
    )


def _format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def _calculate_megapixels(width: int, height: int) -> float:
    """Calculate megapixels from dimensions."""
    return (width * height) / 1000000


# Initialize page state
if 'library_page' not in st.session_state:
    st.session_state.library_page = 1

if 'library_filters' not in st.session_state:
    st.session_state.library_filters = {}