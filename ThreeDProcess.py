import sys
import numpy as np
import pandas as pd
import os
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QApplication, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QComboBox, QGridLayout, QScrollArea,
    QTableWidget, QTableWidgetItem, QGroupBox, QSizePolicy,
    QSpinBox, QFileDialog, QMessageBox, QCheckBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

class DataProcessor(QMainWindow):
    # Signal to notify when processing is complete
    processingComplete = pyqtSignal(dict)
    
    def __init__(self, loaded_data=None):
        super().__init__()
        self.title = 'Data Processing Module'
        self.loaded_data = loaded_data or {}
        self.processed_data = {}
        self.current_mass_index = 0  # Index into available m/z values
        self.mz_values = []  # Will store the m/z values from the data
        self.max_width = 0
        self.max_height = 0
        self.image_canvases = []
        self.initUI()
        
        # Initialize with any loaded data
        self.updateDatasetList()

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
        
        # Add load data button
        self.load_btn = QPushButton('Load Data File', self)
        self.load_btn.clicked.connect(self.loadDataFile)
        control_layout.addWidget(self.load_btn)
        
        # Add m/z selection dropdown
        self.mz_combo = QComboBox()
        self.mz_combo.currentIndexChanged.connect(self.mzValueChanged)
        control_layout.addWidget(QLabel('m/z Value:'))
        control_layout.addWidget(self.mz_combo)
        
        # Add normalize checkbox
        self.normalize_checkbox = QCheckBox('Normalize to Total Ion Count')
        self.normalize_checkbox.setChecked(True)
        self.normalize_checkbox.stateChanged.connect(self.processAllData)
        control_layout.addWidget(self.normalize_checkbox)
        
        # Add process button
        self.process_btn = QPushButton('Process All Data', self)
        self.process_btn.clicked.connect(self.processAllData)
        control_layout.addWidget(self.process_btn)
        
        # Add export button
        self.export_btn = QPushButton('Send to Viewer', self)
        self.export_btn.clicked.connect(self.exportProcessedData)
        control_layout.addWidget(self.export_btn)
        
        main_layout.addWidget(control_panel)
    
        # Create scroll area for images
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        
        # Create container widget for the grid
        self.image_container = QWidget()
        self.image_grid = QGridLayout(self.image_container)
        
        # Set grid spacing
        self.image_grid.setHorizontalSpacing(10)
        self.image_grid.setVerticalSpacing(10)
        
        self.scroll_area.setWidget(self.image_container)
        
        main_layout.addWidget(self.scroll_area, stretch=1)
    
        # Add status message label
        self.status_label = QLabel('Ready - No data loaded')
        main_layout.addWidget(self.status_label)

    def loadDataFile(self):
        """Load data from a text file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Data File",
            "",
            "Text Files (*.txt);;All Files (*)"
        )
        
        if not file_path:
            return
            
        try:
            # Load and parse data according to the specified format
            raw_data, mz_values, total_ion_counts = self.parseDataFile(file_path)
            
            if raw_data is None:
                self.status_label.setText('Failed to parse data file')
                return
                
            # Create a dataset structure
            dataset_name = os.path.basename(file_path)
            file_name = 'main'
            
            self.loaded_data = {
                dataset_name: {
                    'files': {
                        file_name: {
                            'data': raw_data,
                            'total_ion_counts': total_ion_counts
                        }
                    },
                    'path': os.path.dirname(file_path),
                    'mz_values': mz_values
                }
            }
            
            # Store m/z values and update dropdown
            self.mz_values = mz_values
            self.updateMzCombo()
            
            # Update UI
            self.updateDatasetList()
            self.status_label.setText(f'Loaded data from {dataset_name} with {len(mz_values)} m/z values')
            
        except Exception as e:
            QMessageBox.critical(
                self,
                'Error',
                f'Failed to load data: {str(e)}'
            )
            self.status_label.setText(f'Error loading file: {str(e)}')

    def parseDataFile(self, file_path):
        """Parse data file according to the specified format"""
        try:
            with open(file_path, 'r') as f:
                lines = f.readlines()
                
            # Check if there are enough lines
            if len(lines) < 5:
                QMessageBox.warning(self, 'Warning', 'File has insufficient data')
                return None, [], []
                
            # Parse header information
            # Row 4: m/z values (0-indexed would be row 3)
            mz_line = lines[3].strip().split()
            mz_values = []
            
            # Extract m/z values from columns 4 to end-3
            for i in range(0, len(mz_line) - 3):
                try:
                    mz_values.append(float(mz_line[i]))
                except ValueError:
                    # Skip non-numeric values
                    pass
                    
            # Parse data rows (starting from row 5, 0-indexed would be row 4)
            data_rows = []
            total_ion_counts = []
            
            for line in lines[4:]:
                line = line.strip()
                if not line:
                    continue
                    
                values = line.split()
                if len(values) < 4:  # Need at least scan, x, y, and one data point
                    continue
                    
                try:
                    # Extract scan number, x, y
                    scan_num = int(values[0])
                    x_coord = float(values[1])
                    y_coord = float(values[2])
                    
                    # Extract intensity values (columns 4 to end-3)
                    intensity_values = []
                    for i in range(3, len(values) - 3):
                        intensity_values.append(float(values[i]))
                        
                    # Extract total ion count (last column)
                    total_ion_count = float(values[-1])
                    
                    # Collect data
                    row = [scan_num, x_coord, y_coord] + intensity_values
                    data_rows.append(row)
                    total_ion_counts.append(total_ion_count)
                    
                except (ValueError, IndexError) as e:
                    # Skip lines that can't be converted
                    print(f"Error parsing line: {line}. Error: {str(e)}")
                    continue
                    
            # Convert to numpy array
            if not data_rows:
                QMessageBox.warning(self, 'Warning', 'No valid data rows found in file')
                return None, [], []
                
            data_array = np.array(data_rows)
            total_ion_counts = np.array(total_ion_counts)
            
            return data_array, mz_values, total_ion_counts
            
        except Exception as e:
            QMessageBox.critical(
                self,
                'Error',
                f'Failed to parse file: {str(e)}'
            )
            return None, [], []

    def updateMzCombo(self):
        """Update the m/z value dropdown with available values"""
        self.mz_combo.clear()
        
        if self.mz_values:
            # Add m/z values to dropdown
            for mz in self.mz_values:
                self.mz_combo.addItem(f"{mz:.4f}")
                
            # Select first value by default
            self.mz_combo.setCurrentIndex(0)
            self.current_mass_index = 0
        else:
            self.mz_combo.addItem("No m/z values available")
            self.current_mass_index = -1

    def updateDatasetList(self):
        """Update the UI with currently loaded datasets"""
        if not self.loaded_data:
            self.status_label.setText('No data loaded')
            self.process_btn.setEnabled(False)
            self.export_btn.setEnabled(False)
            return
        
        # Enable buttons
        self.process_btn.setEnabled(True)
        
        # Extract m/z values from the first dataset
        for dataset_name, dataset in self.loaded_data.items():
            if 'mz_values' in dataset and dataset['mz_values']:
                self.mz_values = dataset['mz_values']
                self.updateMzCombo()
                break
        
        # Update status
        self.status_label.setText(f'{len(self.loaded_data)} datasets loaded and ready for processing')
        
        # Process the data automatically
        self.processAllData()

    def clearImages(self):
        """Clear all images from the grid"""
        # Remove all widgets from the grid
        for i in reversed(range(self.image_grid.count())):
            item = self.image_grid.itemAt(i)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.setParent(None)
        
        # Clear the canvas list
        self.image_canvases = []

    def mzValueChanged(self, index):
        """Handle m/z selection change"""
        if index >= 0 and index < len(self.mz_values):
            self.current_mass_index = index
            
            # Reprocess data with the new m/z value
            if self.loaded_data:
                self.processAllData()

    def processAllData(self):
        """Process all loaded datasets with the selected m/z value"""
        if not self.loaded_data:
            self.status_label.setText('No data loaded')
            return
        
        if not self.mz_values or self.current_mass_index < 0 or self.current_mass_index >= len(self.mz_values):
            self.status_label.setText('No valid m/z values available')
            return
        
        self.status_label.setText('Processing all datasets...')
        
        # Clear existing images
        self.clearImages()
        
        # Clear processed data
        self.processed_data = {}
        
        # First pass: determine max width and height across all datasets
        self.max_width = 0
        self.max_height = 0
        
        for dataset_name, dataset in self.loaded_data.items():
            for file_name, file_data in dataset['files'].items():
                data = file_data['data']
                
                # According to instructions:
                # Column 1 (index 0): scan number
                # Column 2 (index 1): x-coordinate
                # Column 3 (index 2): y-coordinate
                if data.shape[1] > 2:
                    x_values = data[:, 1]  # x is in column 2 (index 1)
                    y_values = data[:, 2]  # y is in column 3 (index 2)
                    
                    # Get min and max for x and y to determine dimensions
                    min_x, max_x = np.min(x_values), np.max(x_values)
                    min_y, max_y = np.min(y_values), np.max(y_values)
                    
                    width = max_x - min_x
                    height = max_y - min_y
                    
                    # Update max dimensions
                    if width > self.max_width:
                        self.max_width = width
                    if height > self.max_height:
                        self.max_height = height
        
        # Get normalize option
        normalize = self.normalize_checkbox.isChecked()
        
        # Get current m/z value for display
        # Check if mz_values exists and has valid content
        try:
            current_mz = self.mz_values[self.current_mass_index]
        except (IndexError, TypeError):
            self.status_label.setText('Invalid m/z value index')
            return
        
        # Process each dataset
        row = 0
        col = 0
        max_cols = 3  # Number of columns in the grid
        image_count = 0
        
        for dataset_name, dataset in self.loaded_data.items():
            # Create a dictionary for processed data
            processed_dataset = {
                'files': {},
                'path': dataset['path'],
                'mz_value': current_mz
            }
            
            # Process each file
            for file_name, file_data in dataset['files'].items():
                data = file_data['data']
                total_ion_counts = file_data.get('total_ion_counts', None)
                
                # Check data format and determine the intensity column index
                intensity_index = -1
                
                # If data has enough columns, try to use the m/z index
                if data.shape[1] > 3 + self.current_mass_index:
                    intensity_index = 3 + self.current_mass_index
                # Otherwise use the last column before any special columns at the end
                elif data.shape[1] > 3:
                    intensity_index = min(3, data.shape[1] - 1)  # Use column 4 (index 3) as fallback
                
                if intensity_index < 0 or intensity_index >= data.shape[1]:
                    # Skip this file if we can't identify the right column
                    self.status_label.setText(f"Warning: {file_name} has insufficient data columns")
                    continue
                
                # Extract x, y and intensity values
                x_values = data[:, 1]  # x is in column 2 (index 1)
                y_values = data[:, 2]  # y is in column 3 (index 2)
                mass_values = data[:, intensity_index]  # Current m/z value intensity
                
                # Normalize by total ion count if requested and available
                if normalize and total_ion_counts is not None and len(total_ion_counts) == len(mass_values):
                    # Avoid division by zero
                    norm_factors = np.where(total_ion_counts > 0, total_ion_counts, 1)
                    mass_values = mass_values / norm_factors
                
                # Center the data
                center_x = (np.min(x_values) + np.max(x_values)) / 2
                center_y = (np.min(y_values) + np.max(y_values)) / 2
                
                centered_x = x_values - center_x
                centered_y = y_values - center_y
                
                # Create a group for this file
                group = QGroupBox(f"{dataset_name} - {file_name}")
                group.setMinimumSize(350, 350)  # Set a minimum size to ensure consistency
                group.setMaximumSize(350, 350)  # Set a maximum size to ensure consistency
                group_layout = QVBoxLayout(group)
                
                # Create figure and axes with fixed size to ensure consistency
                figure = Figure(figsize=(4, 4), dpi=75)  # Fixed size figure
                canvas = FigureCanvas(figure)
                canvas.setMinimumSize(300, 300)  # Minimum size for consistency
                canvas.setMaximumSize(300, 300)  # Maximum size for consistency
                canvas.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)  # Fixed size policy
                
                axes = figure.add_subplot(111)
                
                # Create a scatter plot
                scatter = axes.scatter(
                    centered_x, centered_y,
                    c=mass_values, cmap='viridis',
                    alpha=0.7, s=5, marker='o'
                )
                
                # Set equal aspect ratio and limits based on max dimensions
                axes.set_aspect('equal')
                half_max_width = self.max_width / 2
                half_max_height = self.max_height / 2
                axes.set_xlim(-half_max_width, half_max_width)
                axes.set_ylim(-half_max_height, half_max_height)
                
                # Add title and labels
                title = f"m/z {current_mz:.4f}"
                if normalize:
                    title += " (Normalized)"
                axes.set_title(title)
                axes.set_xlabel('X')
                axes.set_ylabel('Y')

                # Hide the axes borders but keep tick marks and labels - this is added 
                for spine in axes.spines.values():
                    spine.set_visible(False)


                # Add colorbar the same height as the plot
                from mpl_toolkits.axes_grid1 import make_axes_locatable
                divider = make_axes_locatable(axes)
                cax = divider.append_axes("right", size="5%", pad=0.05)
                figure.colorbar(scatter, cax=cax)
                    

                
                # Add colorbar
                #  figure.colorbar(scatter, ax=axes)
                
                # Adjust layout with tight padding
                figure.tight_layout(pad=0.5)
                
                # Add to layout
                group_layout.addWidget(canvas)
                group_layout.setContentsMargins(5, 5, 5, 5)  # Minimal margins
                
                # Calculate row and column for grid layout
                col = image_count % max_cols
                row = image_count // max_cols
                
                # Add widget to grid
                self.image_grid.addWidget(group, row, col)
                
                # Store the canvas
                self.image_canvases.append(canvas)
                
                # Store processed data
                processed_dataset['files'][file_name] = {
                    'data': data,
                    'centered_x': centered_x,
                    'centered_y': centered_y,
                    'mass_values': mass_values,
                    'center_x': center_x,
                    'center_y': center_y,
                    'max_width': self.max_width,
                    'max_height': self.max_height,
                    'mz_value': current_mz,
                    'normalized': normalize
                }
                
                # Increment image count
                image_count += 1
            
            # Add processed dataset to processed data
            self.processed_data[dataset_name] = processed_dataset
        
        # Update status
        norm_text = " (normalized)" if normalize else ""
        self.status_label.setText(f'Processed {len(self.processed_data)} datasets using m/z {current_mz:.4f}{norm_text}')
        
        # Enable export button if we have processed data
        self.export_btn.setEnabled(len(self.processed_data) > 0)

    def exportProcessedData(self):
        """Send processed data to the viewer"""
        if not self.processed_data:
            self.status_label.setText('No processed data to export')
            return
        
        # Emit signal that processing is complete
        self.processingComplete.emit(self.processed_data)
        self.status_label.setText('Data sent to viewer')

    def setLoadedData(self, data):
        """Set the loaded data from an external source (like the data loader)"""
        self.loaded_data = data
        self.updateDatasetList()

    def getProcessedData(self):
        """Return the processed data for use in other modules"""
        return self.processed_data

def main():
    app = QApplication(sys.argv)
    
    # Apply fusion style for better look and feel
    app.setStyle('Fusion')
    
    processor = DataProcessor()
    processor.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()