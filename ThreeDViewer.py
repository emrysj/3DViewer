import sys
import numpy as np
import pandas as pd
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QApplication, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QComboBox, QSlider, QDoubleSpinBox,
    QCheckBox, QGroupBox, QMessageBox, QSpinBox, QScrollArea,
    QSizePolicy, QGridLayout, QTabWidget, QRadioButton, QButtonGroup
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import matplotlib.colors as mcolors
from matplotlib import cm
import scipy.ndimage

class DataViewer(QMainWindow):
    def __init__(self, processed_data=None):
        super().__init__()
        self.title = 'Data Viewing Module'
        self.processed_data = processed_data or {}
        self.current_view_mode = '2D'  # Default to 2D view
        self.colormap = 'viridis'
        self.point_size = 5
        self.opacity = 0.7
        
        # Z-offset parameters
        self.z_offset = 10.0  # Default z-offset for 3D view
        self.auto_z_offset = True  # Auto calculate z-offset
        
        # Slicing parameters
        self.slice_axis = 'z'  # Default slice axis
        self.slice_position = 0.5  # Position from 0 to 1
        
        # Isosurface parameters
        self.iso_threshold = 0.5  # Default threshold (0-1)
        self.iso_opacity = 0.7
        
        # Voxel parameters
        self.voxel_threshold = 0.3  # Default threshold (0-1)
        self.voxel_opacity = 0.7
        self.voxel_smoothing = False  # Enable/disable smoothing
        self.voxel_smoothing_sigma = 0.5  # Smoothing factor
        
        # Display parameters
        self.image_canvases = []
        self.max_width = 0
        self.max_height = 0
        
        # Data matrix for consolidated view
        self.data_matrix = None
        self.dataset_z_positions = {}  # Maps dataset names to z positions
        
        self.initUI()
        
        # Initialize with any processed data
        if processed_data:
            self.updateView()

    def initUI(self):
        self.setWindowTitle(self.title)
        self.setGeometry(100, 100, 1200, 800)

        # Create central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Create control panel at the top
        control_panel = QWidget()
        control_layout = QHBoxLayout(control_panel)
        
        # Add view mode selection
        self.view_mode_combo = QComboBox()
        self.view_mode_combo.addItems(['2D View', '3D View', 'Slice View', 'Isosurface View', 'Voxel View'])
        self.view_mode_combo.currentIndexChanged.connect(self.viewModeChanged)
        control_layout.addWidget(QLabel("View Mode:"))
        control_layout.addWidget(self.view_mode_combo)
        
        # Add colormap selection
        self.colormap_combo = QComboBox()
        self.colormap_combo.addItems(['viridis', 'plasma', 'inferno', 'magma', 'cividis', 'jet', 'rainbow', 'coolwarm'])
        self.colormap_combo.setCurrentText(self.colormap)
        self.colormap_combo.currentTextChanged.connect(self.updateView)
        control_layout.addWidget(QLabel("Colormap:"))
        control_layout.addWidget(self.colormap_combo)
        
        main_layout.addWidget(control_panel)

        # Create tab widget for advanced controls
        self.control_tabs = QTabWidget()
        
        # Display tab
        display_tab = QWidget()
        display_layout = QHBoxLayout(display_tab)
        
        # Add point size control
        self.point_size_spinner = QDoubleSpinBox()
        self.point_size_spinner.setRange(1, 20)
        self.point_size_spinner.setSingleStep(0.5)
        self.point_size_spinner.setValue(self.point_size)
        self.point_size_spinner.valueChanged.connect(lambda v: self.updatePointSize(v))
        display_layout.addWidget(QLabel("Point Size:"))
        display_layout.addWidget(self.point_size_spinner)
        
        # Add opacity control
        self.opacity_spinner = QDoubleSpinBox()
        self.opacity_spinner.setRange(0.1, 1.0)
        self.opacity_spinner.setSingleStep(0.1)
        self.opacity_spinner.setValue(self.opacity)
        self.opacity_spinner.valueChanged.connect(lambda v: self.updateOpacity(v))
        display_layout.addWidget(QLabel("Opacity:"))
        display_layout.addWidget(self.opacity_spinner)
        
        self.control_tabs.addTab(display_tab, "Display")
        
        # 3D View tab
        three_d_tab = QWidget()
        three_d_layout = QGridLayout(three_d_tab)
        
        # Add z-offset controls
        self.z_offset_spinner = QDoubleSpinBox()
        self.z_offset_spinner.setRange(0.1, 100.0)
        self.z_offset_spinner.setSingleStep(1.0)
        self.z_offset_spinner.setValue(self.z_offset)
        self.z_offset_spinner.valueChanged.connect(lambda v: self.updateZOffset(v))
        three_d_layout.addWidget(QLabel("Z-Offset:"), 0, 0)
        three_d_layout.addWidget(self.z_offset_spinner, 0, 1)
        
        # Auto calculate z-offset checkbox
        self.auto_z_checkbox = QCheckBox("Auto Z-Offset")
        self.auto_z_checkbox.setChecked(self.auto_z_offset)
        self.auto_z_checkbox.stateChanged.connect(self.toggleAutoZOffset)
        three_d_layout.addWidget(self.auto_z_checkbox, 0, 2)
        
        self.control_tabs.addTab(three_d_tab, "3D View")
        
        # Slicing tab
        slice_tab = QWidget()
        slice_layout = QGridLayout(slice_tab)
        
        # Add slice axis selection
        self.axis_group = QButtonGroup()
        self.x_axis_radio = QRadioButton("X Axis")
        self.y_axis_radio = QRadioButton("Y Axis")
        self.z_axis_radio = QRadioButton("Z Axis")
        self.axis_group.addButton(self.x_axis_radio, 0)
        self.axis_group.addButton(self.y_axis_radio, 1)
        self.axis_group.addButton(self.z_axis_radio, 2)
        self.z_axis_radio.setChecked(True)  # Default to Z axis
        
        slice_layout.addWidget(QLabel("Slice Axis:"), 0, 0)
        slice_layout.addWidget(self.x_axis_radio, 0, 1)
        slice_layout.addWidget(self.y_axis_radio, 0, 2)
        slice_layout.addWidget(self.z_axis_radio, 0, 3)
        
        # Connect axis selection to update function
        self.axis_group.buttonClicked.connect(self.updateSliceAxis)
        
        # Add slice position slider
        self.slice_slider = QSlider(Qt.Orientation.Horizontal)
        self.slice_slider.setRange(0, 100)
        self.slice_slider.setValue(int(self.slice_position * 100))
        self.slice_slider.valueChanged.connect(self.updateSlicePosition)
        
        slice_layout.addWidget(QLabel("Slice Position:"), 1, 0)
        slice_layout.addWidget(self.slice_slider, 1, 1, 1, 3)
        
        self.control_tabs.addTab(slice_tab, "Slicing")
        
        # Isosurface tab
        iso_tab = QWidget()
        iso_layout = QGridLayout(iso_tab)
        
        # Add isosurface threshold slider
        self.iso_threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.iso_threshold_slider.setRange(0, 100)
        self.iso_threshold_slider.setValue(int(self.iso_threshold * 100))
        self.iso_threshold_slider.valueChanged.connect(self.updateIsoThreshold)
        
        iso_layout.addWidget(QLabel("Threshold:"), 0, 0)
        iso_layout.addWidget(self.iso_threshold_slider, 0, 1)
        self.iso_threshold_value = QLabel(f"{self.iso_threshold:.2f}")
        iso_layout.addWidget(self.iso_threshold_value, 0, 2)
        
        # Add isosurface opacity control
        self.iso_opacity_spinner = QDoubleSpinBox()
        self.iso_opacity_spinner.setRange(0.1, 1.0)
        self.iso_opacity_spinner.setSingleStep(0.1)
        self.iso_opacity_spinner.setValue(self.iso_opacity)
        self.iso_opacity_spinner.valueChanged.connect(lambda v: self.updateIsoOpacity(v))
        
        iso_layout.addWidget(QLabel("Opacity:"), 1, 0)
        iso_layout.addWidget(self.iso_opacity_spinner, 1, 1)
        
        self.control_tabs.addTab(iso_tab, "Isosurface")
        
        main_layout.addWidget(self.control_tabs)

    
        voxel_tab = QWidget()
        voxel_layout = QGridLayout(voxel_tab)

        # Add voxel threshold slider
        self.voxel_threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.voxel_threshold_slider.setRange(0, 100)
        self.voxel_threshold_slider.setValue(int(self.voxel_threshold * 100))
        self.voxel_threshold_slider.valueChanged.connect(self.updateVoxelThreshold)
        
        voxel_layout.addWidget(QLabel("Threshold:"), 0, 0)
        voxel_layout.addWidget(self.voxel_threshold_slider, 0, 1)
        self.voxel_threshold_value = QLabel(f"{self.voxel_threshold:.2f}")
        voxel_layout.addWidget(self.voxel_threshold_value, 0, 2)
        
        # Add voxel opacity control
        self.voxel_opacity_spinner = QDoubleSpinBox()
        self.voxel_opacity_spinner.setRange(0.1, 1.0)
        self.voxel_opacity_spinner.setSingleStep(0.1)
        self.voxel_opacity_spinner.setValue(self.voxel_opacity)
        self.voxel_opacity_spinner.valueChanged.connect(lambda v: self.updateVoxelOpacity(v))
        
        voxel_layout.addWidget(QLabel("Opacity:"), 1, 0)
        voxel_layout.addWidget(self.voxel_opacity_spinner, 1, 1)
        
        # Add smoothing checkbox and sigma control
        self.smoothing_checkbox = QCheckBox("Enable Smoothing")
        self.smoothing_checkbox.setChecked(self.voxel_smoothing)
        self.smoothing_checkbox.stateChanged.connect(self.toggleVoxelSmoothing)
        
        voxel_layout.addWidget(self.smoothing_checkbox, 2, 0, 1, 2)
        
        self.smoothing_sigma_spinner = QDoubleSpinBox()
        self.smoothing_sigma_spinner.setRange(0.1, 2.0)
        self.smoothing_sigma_spinner.setSingleStep(0.1)
        self.smoothing_sigma_spinner.setValue(self.voxel_smoothing_sigma)
        self.smoothing_sigma_spinner.valueChanged.connect(lambda v: self.updateSmoothingSigma(v))
        self.smoothing_sigma_spinner.setEnabled(self.voxel_smoothing)
        
        voxel_layout.addWidget(QLabel("Smoothing Factor:"), 3, 0)
        voxel_layout.addWidget(self.smoothing_sigma_spinner, 3, 1)
        
        self.control_tabs.addTab(voxel_tab, "Voxel View")


        # Create scroll area for main display
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        # Create container widget for the grid
        self.view_container = QWidget()
        self.view_layout = QVBoxLayout(self.view_container)
        scroll_area.setWidget(self.view_container)
        
        main_layout.addWidget(scroll_area, stretch=1)

        # Add status message label
        self.status_label = QLabel('Ready - No data loaded')
        main_layout.addWidget(self.status_label)


    def updateVoxelThreshold(self, value):
        """Update voxel threshold from slider"""
        self.voxel_threshold = value / 100.0  # Convert 0-100 to 0-1
        self.voxel_threshold_value.setText(f"{self.voxel_threshold:.2f}")
        if self.current_view_mode == 'Voxel View':
            self.updateView()
    
    def updateVoxelOpacity(self, value):
        """Update voxel opacity"""
        self.voxel_opacity = value
        if self.current_view_mode == 'Voxel View':
            self.updateView()
    
    def toggleVoxelSmoothing(self):
        """Toggle voxel smoothing"""
        self.voxel_smoothing = self.smoothing_checkbox.isChecked()
        self.smoothing_sigma_spinner.setEnabled(self.voxel_smoothing)
        if self.current_view_mode == 'Voxel View':
            self.updateView()
    
    def updateSmoothingSigma(self, value):
        """Update smoothing sigma value"""
        self.voxel_smoothing_sigma = value
        if self.voxel_smoothing and self.current_view_mode == 'Voxel View':
            self.updateView()


    def createVoxelView(self):
        """Create a 3D voxel representation of the data"""
        # Create a single figure for 3D view
        figure = Figure(figsize=(10, 8), dpi=100)
        canvas = FigureCanvas(figure)
        canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        axes = figure.add_subplot(111, projection='3d')
        
        # Add toolbar for 3D navigation
        toolbar = NavigationToolbar(canvas, self)
        
        # Add to layout
        self.view_layout.addWidget(toolbar)
        self.view_layout.addWidget(canvas)
        
        # Extract data from the matrix
        all_x = self.data_matrix['all_x']
        all_y = self.data_matrix['all_y']
        all_z = self.data_matrix['all_z']
        all_values = self.data_matrix['all_values']
        min_x = self.data_matrix['min_x']
        max_x = self.data_matrix['max_x']
        min_y = self.data_matrix['min_y']
        max_y = self.data_matrix['max_y']
        min_z = self.data_matrix['min_z']
        max_z = self.data_matrix['max_z']
        
        # Determine voxel resolution (balance detail vs. performance)
        voxel_res = min(30, len(self.processed_data) * 5)  # Reasonable default
        
        # Create a regular grid for voxelization
        from scipy import ndimage
        
        # Create 3D grid coordinates
        x_edges = np.linspace(min_x, max_x, voxel_res+1)
        y_edges = np.linspace(min_y, max_y, voxel_res+1)
        z_edges = np.linspace(min_z, max_z, voxel_res+1)
        
        # Calculate voxel sizes
        x_size = (max_x - min_x) / voxel_res
        y_size = (max_y - min_y) / voxel_res
        z_size = (max_z - min_z) / voxel_res
        
        # Initialize empty voxel grid
        voxel_grid = np.zeros((voxel_res, voxel_res, voxel_res))
        
        # Bin data points into voxels
        x_indices = np.clip(np.floor((all_x - min_x) / x_size).astype(int), 0, voxel_res-1)
        y_indices = np.clip(np.floor((all_y - min_y) / y_size).astype(int), 0, voxel_res-1)
        z_indices = np.clip(np.floor((all_z - min_z) / z_size).astype(int), 0, voxel_res-1)
        
        # Accumulate values in voxels (using maximum value when multiple points map to same voxel)
        for i in range(len(all_x)):
            x_idx, y_idx, z_idx = x_indices[i], y_indices[i], z_indices[i]
            voxel_grid[x_idx, y_idx, z_idx] = max(voxel_grid[x_idx, y_idx, z_idx], all_values[i])
        
        # Normalize voxel values to 0-1
        if np.max(voxel_grid) > np.min(voxel_grid):
            normalized_grid = (voxel_grid - np.min(voxel_grid)) / (np.max(voxel_grid) - np.min(voxel_grid))
        else:
            normalized_grid = np.zeros_like(voxel_grid)
        
        # Create voxel mask based on threshold
        voxel_mask = normalized_grid >= self.voxel_threshold
        
        # Apply optional smoothing if enabled
        if self.voxel_smoothing:
            # Apply gaussian filter to smooth the voxel boundaries
            sigma = self.voxel_smoothing_sigma
            voxel_mask = ndimage.gaussian_filter(voxel_mask.astype(float), sigma=sigma) >= 0.5
        
        # Get colors based on values
        cmap = plt.get_cmap(self.colormap)
        colors = np.zeros(voxel_grid.shape + (4,))
        
        # Assign colors to each voxel based on normalized value
        for i in range(voxel_res):
            for j in range(voxel_res):
                for k in range(voxel_res):
                    if voxel_mask[i, j, k]:
                        # Get color from colormap
                        rgba = list(cmap(normalized_grid[i, j, k]))
                        # Set alpha
                        rgba[3] = self.voxel_opacity
                        colors[i, j, k] = rgba
        
        # Plot filled voxels
        try:
            # Add diagnostic print statements
            print(f"Voxel resolution: {voxel_res}")
            print(f"Voxel mask shape: {voxel_mask.shape}")
            print(f"Normalized grid shape: {normalized_grid.shape}")
            print(f"Colors array shape: {colors.shape}")
            
            # Create voxel coordinates with EXACT same shape as voxel_mask
            mask_shape = voxel_mask.shape
            print(f"Using mask_shape for indices: {mask_shape}")
            
            # Try a completely different approach - use meshgrid instead of indices
            x_pos = np.linspace(min_x, max_x, mask_shape[0])
            y_pos = np.linspace(min_y, max_y, mask_shape[1])
            z_pos = np.linspace(min_z, max_z, mask_shape[2])
            
            # Create 3D grid with np.meshgrid instead of np.indices
            x, y, z = np.meshgrid(x_pos, y_pos, z_pos, indexing='ij')
            
            print(f"X grid shape: {x.shape}")
            print(f"Y grid shape: {y.shape}")
            print(f"Z grid shape: {z.shape}")
            
            # As a fallback, simplify to just show points in 3D instead of voxels
            # This should at least give us some visualization
            if np.any(voxel_mask):
                # Get coordinates of filled voxels
                filled_coords = np.where(voxel_mask)
                # Convert to data coordinates
                filled_x = min_x + (filled_coords[0] + 0.5) * x_size
                filled_y = min_y + (filled_coords[1] + 0.5) * y_size
                filled_z = min_z + (filled_coords[2] + 0.5) * z_size
                
                # Extract values for coloring
                filled_values = normalized_grid[filled_coords]
                
                # Create a scatter plot instead of voxels
                scatter = axes.scatter(
                    filled_x, filled_y, filled_z,
                    c=filled_values, cmap=self.colormap,
                    alpha=self.voxel_opacity, s=50, marker='s'
                )
                
                axes.set_title(f'Voxel View (Fallback to Cubes) - Threshold: {self.voxel_threshold:.2f}')
                
                # Create colorbar
                plt.colorbar(scatter, ax=axes, label='Value')
            else:
                axes.text(0.5, 0.5, 0.5, 
                         s=f'No voxels found above threshold {self.voxel_threshold}',
                         horizontalalignment='center',
                         verticalalignment='center',
                         transform=axes.transAxes)
                
        except Exception as e:
            # Print exception for debugging
            import traceback
            print(f"Exception in voxel plotting: {str(e)}")
            print(traceback.format_exc())
            
            # If voxel plotting fails, show error message
            axes.text(0.5, 0.5, 0.5,
                     s=f'Error creating voxel view:\n{str(e)}',
                     horizontalalignment='center',
                     verticalalignment='center',
                     transform=axes.transAxes)
            
      #   except Exception as e:
      #       # If voxel plotting fails
       #      axes.text(0.5, 0.5, f'Error creating voxel view:\n{str(e)}', 
      #                horizontalalignment='center',
       #               verticalalignment='center',
       #               transform=axes.transAxes)
            
        # Set axis labels and limits
        axes.set_xlabel('X')
        axes.set_ylabel('Y')
        axes.set_zlabel('Z')
        # axes.set_xlim(min_x, max_x)
        # axes.set_ylim(min_y, max_y)
        # axes.set_zlim(min_z, max_z)
        
        # Set title
        axes.set_title(f'Voxel View - All Datasets (Threshold: {self.voxel_threshold:.2f}, Resolution: {voxel_res}³)')
        
        # Adjust layout
        figure.tight_layout()
        
        # Store the canvas
        self.image_canvases.append(canvas)

    
    def clearView(self):
        """Clear the current view"""
        # Remove all widgets from the view layout
        for i in reversed(range(self.view_layout.count())):
            item = self.view_layout.itemAt(i)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
        
        # Clear the canvas list
        self.image_canvases = []

    def viewModeChanged(self, index):
        """Handle view mode change"""
        view_modes = ['2D View', '3D View', 'Slice View', 'Isosurface View', 'Voxel View']
        if index >= 0 and index < len(view_modes):
            self.current_view_mode = view_modes[index]
            self.updateView()

    def updatePointSize(self, value):
        """Update point size"""
        self.point_size = value
        self.updateView()

    def updateOpacity(self, value):
        """Update opacity"""
        self.opacity = value
        self.updateView()
        
    def updateZOffset(self, value):
        """Update z-offset"""
        self.z_offset = value
        if self.current_view_mode in ['3D View', 'Slice View', 'Isosurface View']:
            self.updateView()
    
    def toggleAutoZOffset(self):
        """Toggle auto z-offset calculation"""
        self.auto_z_offset = self.auto_z_checkbox.isChecked()
        if self.auto_z_offset:
            self.calculateAutoZOffset()
        self.z_offset_spinner.setEnabled(not self.auto_z_offset)
        if self.current_view_mode in ['3D View', 'Slice View', 'Isosurface View']:
            self.updateView()
    
    def calculateAutoZOffset(self):
        """Calculate optimal z-offset based on data dimensions"""
        if not self.processed_data:
            return
            
        # Find the first dataset and file to determine pixel spacing
        for dataset_name, dataset in self.processed_data.items():
            if dataset['files']:
                first_file = next(iter(dataset['files'].values()))
                
                # Calculate average distance between neighboring points
                max_width = first_file.get('max_width', 0)
                max_height = first_file.get('max_height', 0)
                
                if max_width > 0 and max_height > 0:
                    centered_x = first_file.get('centered_x', [])
                    centered_y = first_file.get('centered_y', [])
                    
                    if len(centered_x) > 0 and len(centered_y) > 0:
                        # Estimate average spacing (approximate calculation)
                        x_range = np.max(centered_x) - np.min(centered_x)
                        y_range = np.max(centered_y) - np.min(centered_y)
                        
                        # Count number of unique positions (approximation)
                        x_unique = len(np.unique(np.round(centered_x, 1)))
                        y_unique = len(np.unique(np.round(centered_y, 1)))
                        
                        # Calculate average spacing
                        avg_x_spacing = x_range / max(1, x_unique - 1)
                        avg_y_spacing = y_range / max(1, y_unique - 1)
                        
                        # Set z-offset to average of x and y spacing
                        avg_spacing = (avg_x_spacing + avg_y_spacing) / 2
                        if avg_spacing > 0:
                            self.z_offset = avg_spacing * 2  # 2x spacing for better visualization
                            self.z_offset_spinner.setValue(self.z_offset)
                            return
                
                # If calculation fails, use max dimensions as an alternative
                if max_width > 0 and max_height > 0:
                    self.z_offset = (max_width + max_height) / 20  # Arbitrary scale factor
                    self.z_offset_spinner.setValue(self.z_offset)
                    return
    
    def updateSliceAxis(self, button):
        """Update slice axis based on radio button selection"""
        if button == self.x_axis_radio:
            self.slice_axis = 'x'
        elif button == self.y_axis_radio:
            self.slice_axis = 'y'
        else:
            self.slice_axis = 'z'
            
        if self.current_view_mode == 'Slice View':
            self.updateView()
    
    def updateSlicePosition(self, value):
        """Update slice position from slider"""
        self.slice_position = value / 100.0  # Convert 0-100 to 0-1
        if self.current_view_mode == 'Slice View':
            self.updateView()
    
    def updateIsoThreshold(self, value):
        """Update isosurface threshold from slider"""
        self.iso_threshold = value / 100.0  # Convert 0-100 to 0-1
        self.iso_threshold_value.setText(f"{self.iso_threshold:.2f}")
        if self.current_view_mode == 'Isosurface View':
            self.updateView()
    
    def updateIsoOpacity(self, value):
        """Update isosurface opacity"""
        self.iso_opacity = value
        if self.current_view_mode == 'Isosurface View':
            self.updateView()

    def prepareConsolidatedData(self):
        """Prepare consolidated data from all datasets for visualization"""
        if not self.processed_data:
            return False
            
        # Reset data matrix
        self.data_matrix = {
            'all_x': [],
            'all_y': [],
            'all_z': [],
            'all_values': [],
            'all_dataset_names': [],
            'all_file_names': [],
            'max_width': 0,
            'max_height': 0,
            'max_z': 0,
            'min_x': 0,
            'min_y': 0,
            'min_z': 0,
            'max_x': 0,
            'max_y': 0
        }
        
        self.dataset_z_positions = {}
        current_z_position = 0
        
        # First pass: determine global dimensions
        for dataset_name, dataset in self.processed_data.items():
            for file_name, file_data in dataset['files'].items():
                max_width = file_data.get('max_width', 0)
                max_height = file_data.get('max_height', 0)
                
                if max_width > self.data_matrix['max_width']:
                    self.data_matrix['max_width'] = max_width
                    
                if max_height > self.data_matrix['max_height']:
                    self.data_matrix['max_height'] = max_height
        
        # Second pass: collect all data points with appropriate z-offsets
        for dataset_name, dataset in self.processed_data.items():
            # Store z position for this dataset
            self.dataset_z_positions[dataset_name] = current_z_position
            
            for file_name, file_data in dataset['files'].items():
                centered_x = file_data.get('centered_x', [])
                centered_y = file_data.get('centered_y', [])
                mass_values = file_data.get('mass_values', [])
                
                if len(centered_x) > 0 and len(centered_y) > 0 and len(mass_values) > 0:
                    # Use the current z position for all points in this file
                    z_values = np.full(centered_x.shape, current_z_position)
                    
                    # Append to consolidated arrays
                    self.data_matrix['all_x'].extend(centered_x)
                    self.data_matrix['all_y'].extend(centered_y)
                    self.data_matrix['all_z'].extend(z_values)
                    self.data_matrix['all_values'].extend(mass_values)
                    
                    # Keep track of dataset and file for each point
                    self.data_matrix['all_dataset_names'].extend([dataset_name] * len(centered_x))
                    self.data_matrix['all_file_names'].extend([file_name] * len(centered_x))
                    
                    # Update min/max values
                    if len(self.data_matrix['all_x']) == len(centered_x):  # First dataset
                        self.data_matrix['min_x'] = np.min(centered_x)
                        self.data_matrix['max_x'] = np.max(centered_x)
                        self.data_matrix['min_y'] = np.min(centered_y)
                        self.data_matrix['max_y'] = np.max(centered_y)
                        self.data_matrix['min_z'] = current_z_position
                        self.data_matrix['max_z'] = current_z_position
                    else:
                        self.data_matrix['min_x'] = min(self.data_matrix['min_x'], np.min(centered_x))
                        self.data_matrix['max_x'] = max(self.data_matrix['max_x'], np.max(centered_x))
                        self.data_matrix['min_y'] = min(self.data_matrix['min_y'], np.min(centered_y))
                        self.data_matrix['max_y'] = max(self.data_matrix['max_y'], np.max(centered_y))
                        # Z values are always updated as we increment z_position
                        self.data_matrix['max_z'] = current_z_position
            
            # Increment z position for next dataset
            current_z_position += self.z_offset
        
        # Convert lists to numpy arrays for more efficient operations
        self.data_matrix['all_x'] = np.array(self.data_matrix['all_x'])
        self.data_matrix['all_y'] = np.array(self.data_matrix['all_y'])
        self.data_matrix['all_z'] = np.array(self.data_matrix['all_z'])
        self.data_matrix['all_values'] = np.array(self.data_matrix['all_values'])
        
        return len(self.data_matrix['all_x']) > 0

    def updateView(self):
        """Update the view based on current settings"""
        if not self.processed_data:
            self.status_label.setText("No data loaded")
            return
        
        try:
            # Clear current view
            self.clearView()
            
            # Get selected colormap
            self.colormap = self.colormap_combo.currentText()
            
            # If auto-calculate z-offset is enabled, calculate it
            if self.auto_z_offset:
                self.calculateAutoZOffset()
            
            # Prepare consolidated data from all datasets
            if not self.prepareConsolidatedData():
                self.status_label.setText("Failed to prepare data")
                return
            
            # Dispatch to the appropriate view method
            if self.current_view_mode == '2D View':
                self.create2DView()
            elif self.current_view_mode == '3D View':
                self.create3DView()
            elif self.current_view_mode == 'Slice View':
                self.createSliceView()
            elif self.current_view_mode == 'Isosurface View':
                self.createIsosurfaceView()
            elif self.current_view_mode == 'Voxel View':
                self.createVoxelView()
            
            # Update status
            total_datasets = len(self.processed_data)
            total_files = sum(len(dataset['files']) for dataset in self.processed_data.values())
            self.status_label.setText(f'Viewing all data: {total_datasets} datasets with {total_files} files in {self.current_view_mode}')
            
        except Exception as e:
            QMessageBox.critical(
                self,
                'Error',
                f'Failed to update view: {str(e)}'
            )
            self.status_label.setText(f"Error: {str(e)}")

    def create2DView(self):
        """Create 2D view of all datasets, arranged in a grid"""
        # Create a grid layout for the 2D views
        grid_widget = QWidget()
        grid_layout = QGridLayout(grid_widget)
        self.view_layout.addWidget(grid_widget)
        
        row = 0
        col = 0
        max_cols = 3  # Number of columns in the grid
        
        # Process each dataset
        for dataset_name, dataset in self.processed_data.items():
            # Get the z position for this dataset
            z_position = self.dataset_z_positions.get(dataset_name, 0)
            
            # Create a group for this dataset
            dataset_group = QGroupBox(f"Dataset: {dataset_name} (Z: {z_position:.2f})")
            dataset_layout = QGridLayout(dataset_group)
            
            # Process each file within the dataset
            file_row = 0
            file_col = 0
            max_file_cols = 2  # Number of columns within each dataset grid
            
            for file_name, file_data in dataset['files'].items():
                # Extract data
                centered_x = file_data['centered_x']
                centered_y = file_data['centered_y']
                mass_values = file_data['mass_values']
                max_width = file_data['max_width']
                max_height = file_data['max_height']
                
                # Create figure and axes
                figure = Figure(figsize=(3, 3), dpi=100)
                canvas = FigureCanvas(figure)
                canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
                axes = figure.add_subplot(111)
                
                # Create a scatter plot
                scatter = axes.scatter(
                    centered_x, centered_y,
                    c=mass_values, cmap=self.colormap,
                    alpha=self.opacity, s=self.point_size, marker='o'
                )
                
                # Set equal aspect ratio and limits based on max dimensions
                axes.set_aspect('equal')
                half_max_width = max_width / 2
                half_max_height = max_height / 2
                axes.set_xlim(-half_max_width, half_max_width)
                axes.set_ylim(-half_max_height, half_max_height)
                
                # Add title and labels
                axes.set_title(file_name, fontsize=8)
                axes.set_xlabel('X', fontsize=8)
                axes.set_ylabel('Y', fontsize=8)
                axes.tick_params(labelsize=6)
                
                # Add colorbar
                cbar = figure.colorbar(scatter, ax=axes)
                cbar.ax.tick_params(labelsize=6)
                
                # Adjust layout
                figure.tight_layout()
                
                # Add to layout
                dataset_layout.addWidget(canvas, file_row, file_col)
                
                # Store the canvas
                self.image_canvases.append(canvas)
                
                # Update file grid position
                file_col += 1
                if file_col >= max_file_cols:
                    file_col = 0
                    file_row += 1
            
            # Add the dataset group to the main grid
            grid_layout.addWidget(dataset_group, row, col)
            
            # Update grid position
            col += 1
            if col >= max_cols:
                col = 0
                row += 1

    def create3DView(self):
        """Create 3D view of all datasets"""
        # Create a single figure for 3D view
        figure = Figure(figsize=(10, 8), dpi=100)
        canvas = FigureCanvas(figure)
        canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        axes = figure.add_subplot(111, projection='3d')
        
        # Add toolbar for 3D navigation
        toolbar = NavigationToolbar(canvas, self)
        
        # Add to layout
        self.view_layout.addWidget(toolbar)
        self.view_layout.addWidget(canvas)
        
        # Extract data from the matrix
        all_x = self.data_matrix['all_x']
        all_y = self.data_matrix['all_y']
        all_z = self.data_matrix['all_z']
        all_values = self.data_matrix['all_values']
        
        # Find global min/max for color normalization
        vmin = np.min(all_values)
        vmax = np.max(all_values)
        
        # Don't allow vmin == vmax (causes normalization issues)
        if vmin == vmax:
            vmin -= 0.1
            vmax += 0.1
        
        # Create a scatter plot with all data points
        scatter = axes.scatter(
            all_x, all_y, all_z,
            c=all_values, cmap=self.colormap, vmin=vmin, vmax=vmax,
            alpha=self.opacity, s=self.point_size, marker='o'
        )
        
        # Add colorbar
        figure.colorbar(scatter, ax=axes, label='Mass Value')
        
        # Set labels
        axes.set_xlabel('X')
        axes.set_ylabel('Y')
        axes.set_zlabel('Z')
        
        # Set title
        axes.set_title(f'3D View - All Datasets (Z-offset: {self.z_offset:.2f})')
        
        # Add dataset labels at appropriate Z positions - REMOVE THIS if we don't want the labels. 
        for dataset_name, z_pos in self.dataset_z_positions.items():
            # Add text label at the edge of the plot
            axes.text(
                self.data_matrix['min_x'], 
                self.data_matrix['max_y'], 
                z_pos,
                dataset_name,
                fontsize=8,
                horizontalalignment='left',
                verticalalignment='bottom'
            )
        
        # Adjust layout
        figure.tight_layout()
        
        # Store the canvas
        self.image_canvases.append(canvas)

    def createSliceView(self):
        """Create slice view through the consolidated volume"""
        # Create figure and axes
        figure = Figure(figsize=(10, 8), dpi=100)
        canvas = FigureCanvas(figure)
        canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        axes = figure.add_subplot(111)
        
        # Add toolbar
        toolbar = NavigationToolbar(canvas, self)
        
        # Add to layout
        self.view_layout.addWidget(toolbar)
        self.view_layout.addWidget(canvas)
        
        # Extract data from the matrix
        all_x = self.data_matrix['all_x']
        all_y = self.data_matrix['all_y']
        all_z = self.data_matrix['all_z']
        all_values = self.data_matrix['all_values']
        min_x = self.data_matrix['min_x']
        max_x = self.data_matrix['max_x']
        min_y = self.data_matrix['min_y']
        max_y = self.data_matrix['max_y']
        min_z = self.data_matrix['min_z']
        max_z = self.data_matrix['max_z']
        
        # Calculate the slice plane position
        if self.slice_axis == 'x':
            slice_value = min_x + self.slice_position * (max_x - min_x)
            # Find points near the slice plane
            distance = np.abs(all_x - slice_value)
            threshold = (max_x - min_x) / 50  # Adjust based on data density
            mask = distance < threshold
            
            # Extract slice points
            x_slice = all_y[mask]  # Y becomes X in the plot
            y_slice = all_z[mask]  # Z becomes Y in the plot
            values_slice = all_values[mask]
            
            # Set limits
            axes.set_xlim(min_y, max_y)
            axes.set_ylim(min_z, max_z)
            
            # Show dataset positions on the Z axis
            for dataset_name, z_pos in self.dataset_z_positions.items():
                axes.axhline(y=z_pos, color='gray', linestyle='--', alpha=0.5)
                axes.text(min_y, z_pos, f' {dataset_name}', fontsize=8, verticalalignment='bottom')
            
        elif self.slice_axis == 'y':
            slice_value = min_y + self.slice_position * (max_y - min_y)
            # Find points near the slice plane
            distance = np.abs(all_y - slice_value)
            threshold = (max_y - min_y) / 50  # Adjust based on data density
            mask = distance < threshold
            
            # Extract slice points
            x_slice = all_x[mask]
            y_slice = all_z[mask]
            values_slice = all_values[mask]
            
            # Set limits
            axes.set_xlim(min_x, max_x)
            axes.set_ylim(min_z, max_z)
            
            # Show dataset positions on the Z axis
            for dataset_name, z_pos in self.dataset_z_positions.items():
                axes.axhline(y=z_pos, color='gray', linestyle='--', alpha=0.5)
                axes.text(min_x, z_pos, f' {dataset_name}', fontsize=8, verticalalignment='bottom')
            
        else:  # z axis
            slice_value = min_z + self.slice_position * (max_z - min_z)
            # Find points near the slice plane
            distance = np.abs(all_z - slice_value)
            threshold = (max_z - min_z) / 50  # Adjust based on data density
            mask = distance < threshold
            
            # Extract slice points
            x_slice = all_x[mask]
            y_slice = all_y[mask]
            values_slice = all_values[mask]
            
            # Set limits
            axes.set_xlim(min_x, max_x)
            axes.set_ylim(min_y, max_y)
            
            # Find the closest dataset to this z-position
            closest_dataset = None
            min_distance = float('inf')
            for dataset_name, z_pos in self.dataset_z_positions.items():
                dist = abs(z_pos - slice_value)
                if dist < min_distance:
                    min_distance = dist
                    closest_dataset = dataset_name
            
            if closest_dataset:
                axes.set_title(f'Z-Slice at {slice_value:.2f} (Near dataset: {closest_dataset})')
        
        # Draw the slice
        if len(x_slice) > 0:
            scatter = axes.scatter(
                x_slice, y_slice,
                c=values_slice, cmap=self.colormap,
                alpha=self.opacity, s=self.point_size, marker='o'
            )
            
            # Add colorbar
            plt.colorbar(scatter, ax=axes)
        else:
            axes.text(0.5, 0.5, 'No data points in slice', 
                     horizontalalignment='center',
                     verticalalignment='center',
                     transform=axes.transAxes)






                    # Set axis labels according to slicing direction
        if self.slice_axis == 'x':
            axes.set_xlabel('Y')
            axes.set_ylabel('Z')
            axes.set_title(f'X-Slice at {slice_value:.2f}')
        elif self.slice_axis == 'y':
            axes.set_xlabel('X')
            axes.set_ylabel('Z')
            axes.set_title(f'Y-Slice at {slice_value:.2f}')
        else:  # z axis
            axes.set_xlabel('X')
            axes.set_ylabel('Y')
            # Title is set above when finding closest dataset
        
        # Adjust layout
        figure.tight_layout()
        
        # Store the canvas
        self.image_canvases.append(canvas)

    def createIsosurfaceView(self):
        """Create isosurface view of the consolidated 3D volume"""
        # Create a single figure for 3D view
        figure = Figure(figsize=(10, 8), dpi=100)
        canvas = FigureCanvas(figure)
        canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        axes = figure.add_subplot(111, projection='3d')
        
        # Add toolbar for 3D navigation
        toolbar = NavigationToolbar(canvas, self)
        
        # Add to layout
        self.view_layout.addWidget(toolbar)
        self.view_layout.addWidget(canvas)
        
        # Extract data from the matrix
        all_x = self.data_matrix['all_x']
        all_y = self.data_matrix['all_y']
        all_z = self.data_matrix['all_z']
        all_values = self.data_matrix['all_values']
        min_x = self.data_matrix['min_x']
        max_x = self.data_matrix['max_x']
        min_y = self.data_matrix['min_y']
        max_y = self.data_matrix['max_y']
        min_z = self.data_matrix['min_z']
        max_z = self.data_matrix['max_z']
        
        # Determine grid size for interpolation (balance detail vs. performance)
        grid_size = min(50, len(self.processed_data) * 5)  # Reasonable default
        
        # Create a regular grid for interpolation
        grid_x = np.linspace(min_x, max_x, grid_size)
        grid_y = np.linspace(min_y, max_y, grid_size)
        grid_z = np.linspace(min_z, max_z, grid_size)
        
        # Create 3D grid coordinates
        X, Y, Z = np.meshgrid(grid_x, grid_y, grid_z, indexing='ij')
        
        # Interpolate scattered data to regular grid
        # We'll use nearest neighbor interpolation for simplicity
        from scipy.interpolate import griddata
        
        grid_values = griddata(
            (all_x, all_y, all_z), all_values, 
            (X, Y, Z), method='nearest', 
            fill_value=0
        )
        
        # Scale values to 0-1 range for thresholding
        if np.max(grid_values) > np.min(grid_values):
            normalized_values = (grid_values - np.min(grid_values)) / (np.max(grid_values) - np.min(grid_values))
        else:
            normalized_values = np.zeros_like(grid_values)
        
        # Create isosurface using marching cubes algorithm
        from skimage import measure
        
        # Get the isosurface vertices and faces
        try:
            verts, faces, normals, values = measure.marching_cubes(
                normalized_values, 
                level=self.iso_threshold, 
                spacing=(
                    (max_x - min_x) / (grid_size - 1),
                    (max_y - min_y) / (grid_size - 1),
                    (max_z - min_z) / (grid_size - 1)
                )
            )
            
            # Offset vertices to match original data coordinates
            verts[:, 0] += min_x
            verts[:, 1] += min_y
            verts[:, 2] += min_z
            
            # Create a colormap for the surface
            cmap = plt.get_cmap(self.colormap)
            
            # Plot the isosurface
            mesh = axes.plot_trisurf(
                verts[:, 0], verts[:, 1], verts[:, 2],
                triangles=faces,
                cmap=cmap,
                alpha=self.iso_opacity,
                edgecolor='none'
            )
            
            # Add colorbar
            plt.colorbar(mesh, ax=axes)
            
            # Add dataset labels at appropriate Z positions
            for dataset_name, z_pos in self.dataset_z_positions.items():
                # Add text label at the edge of the plot
                axes.text(
                    min_x, 
                    max_y, 
                    z_pos,
                    dataset_name,
                    fontsize=8,
                    horizontalalignment='left',
                    verticalalignment='bottom'
                )
            
        except Exception as e:
            # If marching cubes fails (e.g., no isosurface at this threshold)
            axes.text(0.5, 0.5, f'No isosurface at threshold {self.iso_threshold}\n{str(e)}', 
                     horizontalalignment='center',
                     verticalalignment='center',
                     transform=axes.transAxes)
            
        # Set axis labels and limits
        axes.set_xlabel('X')
        axes.set_ylabel('Y')
        axes.set_zlabel('Z')
        axes.set_xlim(min_x, max_x)
        axes.set_ylim(min_y, max_y)
        axes.set_zlim(min_z, max_z)
        
        # Set title
        axes.set_title(f'Isosurface View - All Datasets (Threshold: {self.iso_threshold:.2f})')
        
        # Adjust layout
        figure.tight_layout()
        
        # Store the canvas
        self.image_canvases.append(canvas)
    
    def setProcessedData(self, data):
        """Set processed data from an external source (like the data processor)"""
        self.processed_data = data
        # Calculate auto z-offset when new data is loaded
        if self.auto_z_offset:
            self.calculateAutoZOffset()
        self.updateView()

    def getProcessedData(self):
        """Return the processed data for use in other modules"""
        return self.processed_data

def main():
    app = QApplication(sys.argv)
    
    # Apply fusion style for better look and feel
    app.setStyle('Fusion')
    
    viewer = DataViewer()
    viewer.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()