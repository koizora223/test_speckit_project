"""
Search results component for Image Library Management and Retrieval.

This module provides reusable components for displaying similarity search results
with sorting, filtering, and interactive features.
"""

import streamlit as st
from typing import List, Dict, Any, Optional
from pathlib import Path

from app.utils.logging import get_logger

logger = get_logger(__name__)


def display_search_results_grid(
    results: List[Dict[str, Any]],
    columns: int = 4,
    show_similarity_score: bool = True,
    show_rank: bool = True,
    show_filename: bool = True,
    similarity_threshold: float = 0.0,
    on_view_callback=None,
    on_compare_callback=None,
    key_prefix: str = "search_result"
) -> None:
    """
    Display search results in a responsive grid layout.

    Args:
        results: List of search result dictionaries
        columns: Number of columns in grid (2-4 recommended)
        show_similarity_score: Whether to display similarity scores
        show_rank: Whether to display result ranking
        show_filename: Whether to display filename
        similarity_threshold: Minimum similarity score to highlight
        on_view_callback: Callback function for view button
        on_compare_callback: Callback function for compare button
        key_prefix: Prefix for component keys
    """
    if not results:
        st.info("🔍 No search results to display.")
        return

    # Validate columns
    columns = max(1, min(6, columns))

    # Group results in rows
    rows = [results[i:i + columns] for i in range(0, len(results), columns)]

    for row_idx, row_results in enumerate(rows):
        # Create columns for this row
        cols = st.columns(columns)

        for col_idx, result in enumerate(row_results):
            with cols[col_idx]:
                _display_result_card(
                    result=result,
                    show_similarity_score=show_similarity_score,
                    show_rank=show_rank,
                    show_filename=show_filename,
                    similarity_threshold=similarity_threshold,
                    on_view_callback=on_view_callback,
                    on_compare_callback=on_compare_callback,
                    key=f"{key_prefix}_{row_idx}_{col_idx}"
                )


def display_result_card(
    result: Dict[str, Any],
    show_similarity_score: bool = True,
    show_rank: bool = True,
    show_filename: bool = True,
    similarity_threshold: float = 0.0,
    on_view_callback=None,
    on_compare_callback=None,
    key: Optional[str] = None
) -> None:
    """
    Display a single search result card.

    Args:
        result: Search result dictionary
        show_similarity_score: Whether to display similarity score
        show_rank: Whether to display rank
        show_filename: Whether to display filename
        similarity_threshold: Minimum similarity to highlight
        on_view_callback: Callback for view button
        on_compare_callback: Callback for compare button
        key: Unique key for the component
    """
    _display_result_card(
        result=result,
        show_similarity_score=show_similarity_score,
        show_rank=show_rank,
        show_filename=show_filename,
        similarity_threshold=similarity_threshold,
        on_view_callback=on_view_callback,
        on_compare_callback=on_compare_callback,
        key=key
    )


def _display_result_card(
    result: Dict[str, Any],
    show_similarity_score: bool = True,
    show_rank: bool = True,
    show_filename: bool = True,
    similarity_threshold: float = 0.0,
    on_view_callback=None,
    on_compare_callback=None,
    key: Optional[str] = None
) -> None:
    """Internal method to display a single result card."""
    try:
        # Extract result data
        result_image_id = result.get('result_image_id')
        similarity_score = result.get('similarity_score', 0.0)
        rank = result.get('rank', 0)
        filename = result.get('filename', 'Unknown')
        thumbnail_url = result.get('thumbnail_url')

        # Skip if thumbnail not available
        if not thumbnail_url or not Path(thumbnail_url).exists():
            st.warning(f"Thumbnail not found for result {result_image_id}")
            return

        # Determine styling based on similarity score
        is_high_similarity = similarity_score >= similarity_threshold
        score_color, score_text, score_emoji = _get_similarity_styling(similarity_score)

        # Card container with conditional styling
        container_style = _get_card_styling(is_high_similarity)

        with st.container():
            st.markdown(container_style, unsafe_allow_html=True)

            # Display thumbnail
            st.image(
                thumbnail_url,
                caption=None,
                use_column_width=True
            )

            # Result metadata
            if show_rank:
                st.caption(f"#{rank}")

            if show_filename and filename:
                st.write(f"**{filename}**")

            if show_similarity_score:
                st.markdown(
                    f"{score_emoji} **{similarity_score:.3f}** similarity",
                    unsafe_allow_html=True
                )
                st.caption(f"Match quality: {score_text}")

            # Action buttons
            if on_view_callback or on_compare_callback:
                col1, col2 = st.columns(2)

                if on_view_callback:
                    with col1:
                        if st.button("👁️ View", key=f"{key}_view" if key else None):
                            if on_view_callback:
                                on_view_callback(result)

                if on_compare_callback:
                    with col2:
                        if st.button("⚖️ Compare", key=f"{key}_compare" if key else None):
                            if on_compare_callback:
                                on_compare_callback(result)

            st.markdown("</div>", unsafe_allow_html=True)

    except Exception as e:
        logger.error(f"Error displaying result card: {e}")
        st.error(f"Failed to display result: {e}")


def display_search_summary(
    search_metadata: Dict[str, Any],
    results_count: int,
    execution_time_ms: float
) -> None:
    """
    Display search operation summary.

    Args:
        search_metadata: Search metadata dictionary
        results_count: Number of results found
        execution_time_ms: Search execution time in milliseconds
    """
    try:
        model = search_metadata.get('model_used', 'vit').upper()
        threshold = search_metadata.get('similarity_threshold', 0.0)
        max_results = search_metadata.get('max_results', 0)

        st.subheader("📊 Search Summary")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Model", model)

        with col2:
            st.metric("Results", results_count)

        with col3:
            st.metric("Time", f"{execution_time_ms:.1f} ms")

        with col4:
            st.metric("Threshold", f"{threshold:.2f}")

        # Performance indicators
        if execution_time_ms < 1000:
            st.success(f"⚡ Fast search: {execution_time_ms:.1f}ms")
        elif execution_time_ms < 5000:
            st.info(f"⚙️ Normal search: {execution_time_ms:.1f}ms")
        else:
            st.warning(f"🐌 Slow search: {execution_time_ms:.1f}ms")

        # Results breakdown
        if results_count > 0:
            st.write(f"**Found {results_count} similar images** (showing up to {max_results})")

    except Exception as e:
        logger.error(f"Error displaying search summary: {e}")
        st.error(f"Failed to display search summary: {e}")


def filter_search_results(
    results: List[Dict[str, Any]],
    min_similarity: float = 0.0,
    max_similarity: float = 1.0,
    sort_by: str = "similarity",
    sort_order: str = "desc"
) -> List[Dict[str, Any]]:
    """
    Filter and sort search results.

    Args:
        results: List of search result dictionaries
        min_similarity: Minimum similarity score to include
        max_similarity: Maximum similarity score to include
        sort_by: Field to sort by ('similarity', 'rank', 'filename')
        sort_order: Sort order ('asc', 'desc')

    Returns:
        Filtered and sorted results list
    """
    try:
        # Filter by similarity range
        filtered_results = [
            result for result in results
            if min_similarity <= result.get('similarity_score', 0.0) <= max_similarity
        ]

        # Sort results
        if sort_by == 'similarity':
            filtered_results.sort(key=lambda x: x.get('similarity_score', 0.0), reverse=(sort_order == 'desc'))
        elif sort_by == 'rank':
            filtered_results.sort(key=lambda x: x.get('rank', 0), reverse=(sort_order == 'desc'))
        elif sort_by == 'filename':
            filtered_results.sort(key=lambda x: x.get('filename', ''), reverse=(sort_order == 'desc'))

        return filtered_results

    except Exception as e:
        logger.error(f"Error filtering results: {e}")
        return results


def show_search_controls(
    default_threshold: float = 0.7,
    default_max_results: int = 20,
    default_model: str = "vit"
) -> Dict[str, Any]:
    """
    Show interactive search controls.

    Args:
        default_threshold: Default similarity threshold
        default_max_results: Default maximum results
        default_model: Default model selection

    Returns:
        Dictionary with control values
    """
    st.subheader("🎛️ Search Controls")

    col1, col2, col3 = st.columns(3)

    with col1:
        similarity_threshold = st.slider(
            "Similarity Threshold",
            min_value=0.0,
            max_value=1.0,
            value=default_threshold,
            step=0.05,
            help="Minimum similarity score for results"
        )

    with col2:
        max_results = st.slider(
            "Max Results",
            min_value=5,
            max_value=100,
            value=default_max_results,
            step=5,
            help="Maximum number of results to return"
        )

    with col3:
        model_selection = st.selectbox(
            "Model",
            options=['vit', 'resnet'],
            index=0 if default_model == 'vit' else 1,
            help="Computer vision model for similarity search"
        )

    return {
        'threshold': similarity_threshold,
        'max_results': max_results,
        'model': model_selection
    }


def _get_similarity_styling(similarity_score: float) -> tuple:
    """
    Get styling information based on similarity score.

    Args:
        similarity_score: Similarity score (0.0-1.0)

    Returns:
        Tuple of (color_style, text, emoji)
    """
    if similarity_score >= 0.9:
        return ("🟢", "Excellent Match", "🟢")
    elif similarity_score >= 0.8:
        return ("🟡", "Good Match", "🟡")
    elif similarity_score >= 0.7:
        return ("🟠", "Fair Match", "🟠")
    elif similarity_score >= 0.6:
        return ("🟤", "Weak Match", "🟤")
    else:
        return ("🔴", "Very Weak Match", "🔴")


def _get_card_styling(is_high_similarity: bool) -> str:
    """
    Get CSS styling for result card based on similarity.

    Args:
        is_high_similarity: Whether result has high similarity

    Returns:
        CSS styling string
    """
    if is_high_similarity:
        return """
        <div style="
            border: 2px solid #4CAF50;
            border-radius: 10px;
            padding: 15px;
            margin: 10px 0;
            background-color: #f0f9f0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        ">
        """
    else:
        return """
        <div style="
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 10px;
            margin: 5px 0;
            background-color: #fff;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        ">
        """


def export_search_results_csv(results: List[Dict[str, Any]], filename: str = "search_results.csv") -> None:
    """
    Export search results to CSV format.

    Args:
        results: List of search result dictionaries
        filename: Output filename
    """
    try:
        import csv
        from io import StringIO

        # Create CSV content
        output = StringIO()
        if results:
            fieldnames = results[0].keys()
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)

            # Create download button
            st.download_button(
                label="📥 Download Results CSV",
                data=output.getvalue(),
                file_name=filename,
                mime="text/csv"
            )

    except Exception as e:
        logger.error(f"Error exporting results to CSV: {e}")
        st.error(f"Failed to export results: {e}")


# Export all functions
__all__ = [
    'display_search_results_grid',
    'display_result_card',
    'display_search_summary',
    'filter_search_results',
    'show_search_controls',
    'export_search_results_csv'
]
