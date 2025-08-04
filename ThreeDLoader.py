import sys
import os
import numpy as np
import pandas as pd
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QApplication, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QFileDialog, QMessageBox, QTableWidget,
    QTableWidgetItem, QProgressBar, QGridLayout, QGroupBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject

class DataLoader(QMainWindow):
    # Add a signal to notify when data is loaded
    dataLoaded = pyqtSignal(dict)
    
    def __init__(self):
        super().__init__()
        self.title = 'Data Loading Module'
        self.data_files = []
        self.data_dir = ""
        self.loaded_data = {}  # Dictionary to store loaded data
        self.initUI()

    def initUI(self):
        self.setWindowTitle(self.title)
        self.setGeometry(100, 100, 800, 600)

        # Create central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Create project selection section
        project_group = QGroupBox("Project Selection")
        project_layout = QVBoxLayout(project_group)
        
        # Add start project button
        self.start_project_btn = QPushButton('Start Project', self)
        self.start_project_btn.clicked.connect(self.selectProjectFolder)
        project_layout.addWidget(self.start_project_btn)
        
        # Add project path label
        self.project_path_label = QLabel('No project folder selected')
        project_layout.addWidget(self.project_path_label)
        
        main_layout.addWidget(project_group)

        # Create data files section
        data_group = QGroupBox("Data Files")
        data_layout = QVBoxLayout(data_group)
        
        # Add table for showing data files
        self.files_table = QTableWidget()
        self.files_table.setColumnCount(3)
        self.files_table.setHorizontalHeaderLabels(['Filename', 'Size', 'Status'])
        self.files_table.setColumnWidth(0, 300)
        self.files_table.setColumnWidth(1, 100)
        self.files_table.setColumnWidth(2, 150)
        data_layout.addWidget(self.files_table)
        
        main_layout.addWidget(data_group)

        # Create loading controls section
        loading_group = QGroupBox("Loading Controls")
        loading_layout = QHBoxLayout(loading_group)
        
        # Add load all button
        self.load_all_btn = QPushButton('Load All Files', self)
        self.load_all_btn.clicked.connect(self.loadAllFiles)
        self.load_all_btn.setEnabled(False)
        loading_layout.addWidget(self.load_all_btn)
        
        # Add load selected button
        self.load_selected_btn = QPushButton('Load Selected Files', self)
        self.load_selected_btn.clicked.connect(self.loadSelectedFiles)
        self.load_selected_btn.setEnabled(False)
        loading_layout.addWidget(self.load_selected_btn)
        
        main_layout.addWidget(loading_group)

        # Add progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        main_layout.addWidget(self.progress_bar)

        # Add status message label
        self.status_label = QLabel('Ready')
        main_layout.addWidget(self.status_label)

    def selectProjectFolder(self):
        """Open folder selection dialog to choose project directory"""
        folder = QFileDialog.getExistingDirectory(
            self, 
            "Select Project Folder", 
            "", 
            QFileDialog.Option.ShowDirsOnly
        )
        
        if folder:
            self.data_dir = folder
            self.project_path_label.setText(f"Project: {folder}")
            self.scanForDataFiles(folder)
            self.load_all_btn.setEnabled(True)
            self.load_selected_btn.setEnabled(True)

    def scanForDataFiles(self, folder):
        """Scan the selected folder for subfolders, which are our data entries"""
        self.data_files = []
        self.status_label.setText('Scanning for data folders...')
        
        try:
            # Look for subfolders in the specified folder
            for item in os.listdir(folder):
                item_path = os.path.join(folder, item)
                if os.path.isdir(item_path):
                    # Check for the 'imaging' subfolder
                    imaging_path = os.path.join(item_path, 'imaging')
                    
                    if os.path.isdir(imaging_path):
                        # Count text files in the imaging subfolder
                        txt_files = [f for f in os.listdir(imaging_path) if f.endswith('.txt')]
                        num_txt_files = len(txt_files)
                        
                        # Total size of all text files in the imaging subfolder
                        total_size = sum(os.path.getsize(os.path.join(imaging_path, f)) for f in txt_files)
                        
                        self.data_files.append({
                            'filename': item,  # Main folder name
                            'path': item_path,  # Main folder path
                            'imaging_path': imaging_path,  # Path to imaging subfolder
                            'size': total_size,
                            'file_count': num_txt_files,
                            'loaded': False
                        })
            
            # Update the files table
            self.updateFilesTable()
            self.status_label.setText(f'Found {len(self.data_files)} data folders with imaging subfolders')
        
        except Exception as e:
            QMessageBox.critical(
                self,
                'Error',
                f'Failed to scan folder: {str(e)}'
            )
            self.status_label.setText('Error scanning folder')

    def updateFilesTable(self):
        """Update the files table with the currently found data folders"""
        self.files_table.setRowCount(0)
        self.files_table.setColumnCount(4)  # Add a column for file count
        self.files_table.setHorizontalHeaderLabels(['Folder Name', 'Size', 'Files', 'Status'])
        self.files_table.setRowCount(len(self.data_files))
        
        for i, file_info in enumerate(self.data_files):
            # Folder name
            self.files_table.setItem(i, 0, QTableWidgetItem(file_info['filename']))
            
            # Total size
            size_kb = file_info['size'] / 1024
            size_str = f"{size_kb:.2f} KB"
            self.files_table.setItem(i, 1, QTableWidgetItem(size_str))
            
            # File count
            file_count = file_info.get('file_count', 0)
            self.files_table.setItem(i, 2, QTableWidgetItem(str(file_count)))
            
            # Status
            status = "Loaded" if file_info['loaded'] else "Not Loaded"
            status_item = QTableWidgetItem(status)
            self.files_table.setItem(i, 3, status_item)

    def loadAllFiles(self):
        """Load all found data files"""
        if not self.data_files:
            self.status_label.setText('No data files to load')
            return
        
        self.status_label.setText('Loading all files...')
        self.progress_bar.setValue(0)
        
        # Reset loaded status
        for file_info in self.data_files:
            file_info['loaded'] = False
        
        # Load each file
        total_files = len(self.data_files)
        for i, file_info in enumerate(self.data_files):
            try:
                # Load the file
                self.loadDataFile(file_info['path'])
                file_info['loaded'] = True
                
                # Update progress
                progress = int((i + 1) / total_files * 100)
                self.progress_bar.setValue(progress)
                
                # Update status
                self.status_label.setText(f'Loaded {i+1}/{total_files}: {file_info["filename"]}')
                
                # Update table
                self.updateFilesTable()
                QApplication.processEvents()  # Allow GUI to update
                
            except Exception as e:
                QMessageBox.warning(
                    self,
                    'Warning',
                    f'Failed to load {file_info["filename"]}: {str(e)}'
                )
        
        loaded_count = sum(1 for f in self.data_files if f["loaded"])
        self.status_label.setText(f'Loaded {loaded_count}/{total_files} files')
        
        # If we loaded any files, emit the dataLoaded signal
        if loaded_count > 0:
            self.dataLoaded.emit(self.loaded_data)
            # Also call the method assigned by 3D_app if it exists
            if hasattr(self, 'loaded_data_changed') and callable(self.loaded_data_changed):
                self.loaded_data_changed()

    def loadSelectedFiles(self):
        """Load only the selected files from the table"""
        selected_rows = set(item.row() for item in self.files_table.selectedItems())
        
        if not selected_rows:
            self.status_label.setText('No files selected')
            return
        
        self.status_label.setText('Loading selected files...')
        self.progress_bar.setValue(0)
        
        total_selected = len(selected_rows)
        for i, row in enumerate(selected_rows):
            try:
                file_info = self.data_files[row]
                
                # Load the file
                self.loadDataFile(file_info['path'])
                file_info['loaded'] = True
                
                # Update progress
                progress = int((i + 1) / total_selected * 100)
                self.progress_bar.setValue(progress)
                
                # Update status
                self.status_label.setText(f'Loaded {i+1}/{total_selected}: {file_info["filename"]}')
                
                # Update table
                self.updateFilesTable()
                QApplication.processEvents()  # Allow GUI to update
                
            except Exception as e:
                QMessageBox.warning(
                    self,
                    'Warning',
                    f'Failed to load {self.data_files[row]["filename"]}: {str(e)}'
                )
        
        loaded_count = sum(1 for r in selected_rows if self.data_files[r]["loaded"])
        self.status_label.setText(f'Loaded {loaded_count}/{total_selected} files')
        
        # If we loaded any files, emit the dataLoaded signal
        if loaded_count > 0:
            self.dataLoaded.emit(self.loaded_data)
            # Also call the method assigned by 3D_app if it exists
            if hasattr(self, 'loaded_data_changed') and callable(self.loaded_data_changed):
                self.loaded_data_changed()

    def loadDataFile(self, folder_path):
        """Load all text files from the imaging subfolder of a data folder"""
        folder_name = os.path.basename(folder_path)
        
        try:
            # Find the file_info object that matches this folder_path
            file_info = None
            for info in self.data_files:
                if info['path'] == folder_path:
                    file_info = info
                    break
            
            if not file_info or 'imaging_path' not in file_info:
                raise ValueError(f"Cannot find imaging subfolder for {folder_name}")
            
            imaging_path = file_info['imaging_path']
            
            # Get all text files in the imaging folder
            txt_files = [f for f in os.listdir(imaging_path) if f.endswith('.txt')]
            
            if not txt_files:
                raise ValueError(f"No text files found in {folder_name}/imaging/")
            
            # Initialize data structure for this folder
            folder_data = {
                'files': {},
                'path': folder_path,
                'imaging_path': imaging_path
            }
            
            # Variables to store common m/z values across all files
            all_mz_values = []
            
            # Process each text file
            for txt_file in txt_files:
                file_path = os.path.join(imaging_path, txt_file)
                
                try:
                    with open(file_path, 'r') as f:
                        lines = f.readlines()
                    
                    # Check if the file has the expected format
                    if len(lines) < 10:  # Basic check for minimal content
                        self.status_label.setText(f"Warning: {txt_file} has insufficient data")
                        continue
                    
                    # Extract m/z values from the header (line 4, 0-indexed line 3)
                    # This is to make the data compatible with the processor module
                    mz_values = []
                    if len(lines) > 3:
                        header_line = lines[3].strip().split()
                        # Try to extract m/z values - assuming they start at column 4
                        for i in range(0, min(len(header_line), len(header_line) - 3)):
                            try:
                                mz_values.append(float(header_line[i]))
                            except (ValueError, IndexError):
                                # If we can't parse m/z values from the header, generate placeholder values
                                # This ensures compatibility with the processor
                                pass
                    
                    # If no m/z values found, generate placeholders based on the number of data columns
                    if not mz_values and len(lines) > 8:
                        # Get a sample data line to determine column count
                        sample_line = lines[8].strip().split()
                        if len(sample_line) > 3:  # Need at least 4 columns (scan, x, y, value)
                            # Generate placeholder m/z values (100, 101, 102, etc.) for each data column
                            data_columns = len(sample_line) - 3  # Subtract scan, x, y columns
                            mz_values = [100 + i for i in range(data_columns)]
                    
                    # Store m/z values
                    all_mz_values = mz_values if not all_mz_values else all_mz_values
                    
                    # Extract header information and data
                    # Assuming the format from Analyte 1.txt
                    data_array = []
                    total_ion_counts = []
                    
                    # Skip header rows and parse data rows
                    for line in lines[8:]:  # Adjust based on file format
                        line = line.strip()
                        if not line:
                            continue
                            
                        values = line.split()
                        if len(values) >= 8:  # Ensure there are enough columns
                            try:
                                # Extract scan, x, y, and data values
                                scan_num = float(values[0])
                                x_coord = float(values[1])
                                y_coord = float(values[2])
                                
                                # Extract data columns (assuming they start at index 3)
                                # and end 3 columns from the end
                                data_values = []
                                for i in range(3, len(values) - 3):
                                    data_values.append(float(values[i]))
                                
                                # Extract total ion count from the last column
                                try:
                                    total_ion = float(values[-1])
                                except (ValueError, IndexError):
                                    total_ion = sum(data_values)  # Use sum as fallback
                                
                                # Combine all into one row
                                row_data = [scan_num, x_coord, y_coord] + data_values
                                data_array.append(row_data)
                                total_ion_counts.append(total_ion)
                                
                            except ValueError:
                                # Skip lines that can't be converted to float
                                continue
                    
                    # Convert to numpy array for easier manipulation
                    if data_array:
                        data_np = np.array(data_array)
                        tic_np = np.array(total_ion_counts)
                        
                        # Add this file's data to the folder data structure
                        folder_data['files'][txt_file] = {
                            'data': data_np,
                            'total_ion_counts': tic_np,
                            'path': file_path
                        }
                    else:
                        self.status_label.setText(f"Warning: No valid data rows in {txt_file}")
                        
                except Exception as e:
                    self.status_label.setText(f"Warning: Error processing {txt_file}: {str(e)}")
                    continue
            
            # Store the m/z values at the folder level for use by the processor
            folder_data['mz_values'] = all_mz_values
            
            # Only add the folder if we successfully loaded at least one file
            if folder_data['files']:
                self.loaded_data[folder_name] = folder_data
                return True
            else:
                raise ValueError(f"Could not load any valid data files from {folder_name}/imaging/")
                
        except Exception as e:
            raise Exception(f"Error loading folder {folder_name}: {str(e)}")

    def getLoadedData(self):
        """Return the loaded data for use in other modules"""
        return self.loaded_data

def main():
    app = QApplication(sys.argv)
    loader = DataLoader()
    loader.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()