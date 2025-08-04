import sys
import os
import numpy as np
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QApplication, QTabWidget, QVBoxLayout,
    QHBoxLayout, QMessageBox, QFileDialog, QPushButton, QLabel,
    QStatusBar
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject

# Import our custom modules
# Note: Assuming these files are in the same directory
from ThreeDLoader import DataLoader
from ThreeDProcess import DataProcessor
from ThreeDViewer import DataViewer

class IntegratedApplication(QMainWindow):
    def __init__(self):
        super().__init__()
        self.title = '3D Data Viewer Application'
        self.loaded_data = {}
        self.processed_data = {}
        self.initUI()

    def initUI(self):
        self.setWindowTitle(self.title)
        self.setGeometry(50, 50, 1400, 900)

        # Create central widget and tab structure
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Create tab widget
        self.tabs = QTabWidget()
        
        # Create data loader tab
        self.data_loader = DataLoader()
        self.tabs.addTab(self.data_loader, "Data Loading")
        
        # Create data processor tab
        self.data_processor = DataProcessor()
        self.tabs.addTab(self.data_processor, "Data Processing")
        
        # Create data viewer tab
        self.data_viewer = DataViewer()
        self.tabs.addTab(self.data_viewer, "Data Viewing")
        
        # Connect signals between modules
        # Add a custom method to DataLoader to emit signal when data changes
        self.data_loader.loaded_data_changed = lambda: self.transferLoadedData()
        self.data_processor.processingComplete.connect(self.transferProcessedData)
        
        # Connect tab change signal
        self.tabs.currentChanged.connect(self.tabChanged)
        
        main_layout.addWidget(self.tabs)
        
        # Status bar for displaying messages
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage('Ready')

    def transferLoadedData(self):
        """Transfer loaded data from data loader to data processor"""
        self.loaded_data = self.data_loader.getLoadedData()
        self.data_processor.setLoadedData(self.loaded_data)
        
        # Update status
        loaded_count = len(self.loaded_data)
        if loaded_count > 0:
            self.statusBar.showMessage(f'Transferred {loaded_count} loaded data folders to processing module')

    def transferProcessedData(self, processed_data):
        """Transfer processed data from data processor to data viewer"""
        self.processed_data = processed_data
        self.data_viewer.setProcessedData(self.processed_data)
        
        # Update status
        processed_count = len(self.processed_data)
        if processed_count > 0:
            self.statusBar.showMessage(f'Transferred {processed_count} processed data sets to viewing module')
            
            # Switch to the viewing tab
            self.tabs.setCurrentIndex(2)  # index 2 is the Data Viewing tab

    def tabChanged(self, index):
        """Handle tab changes"""
        tab_name = self.tabs.tabText(index)
        
        if tab_name == "Data Processing" and len(self.loaded_data) == 0:
            # If switching to data processing with no loaded data, transfer any available data
            if hasattr(self.data_loader, 'loaded_data') and self.data_loader.loaded_data:
                self.transferLoadedData()
        
        elif tab_name == "Data Viewing" and len(self.processed_data) == 0:
            # If switching to data viewing with no processed data, check if any is available
            processor_data = self.data_processor.getProcessedData()
            if processor_data:
                self.transferProcessedData(processor_data)
            else:
                self.statusBar.showMessage('No processed data available for viewing'.processed_data)
        
        # Update status
        processed_count = len(self.processed_data)
        if processed_count > 0:
            self.statusBar.showMessage(f'Transferred {processed_count} processed data sets to viewing module')

    def tabChanged(self, index):
        """Handle tab changes"""
        tab_name = self.tabs.tabText(index)
        
        if tab_name == "Data Processing" and len(self.loaded_data) == 0:
            # If switching to data processing with no loaded data, transfer any available data
            self.transferLoadedData()
        
        elif tab_name == "Data Viewing" and len(self.processed_data) == 0:
            # If switching to data viewing with no processed data, check if any is available
            processor_data = self.data_processor.getProcessedData()
            if processor_data:
                self.transferProcessedData(processor_data)
            else:
                self.statusBar.showMessage('No processed data available for viewing')

def main():
    app = QApplication(sys.argv)
    
    # Setup application style
    app.setStyle('Fusion')
    
    # Create and show the main window
    main_app = IntegratedApplication()
    main_app.show()
    
    sys.exit(app.exec())

if __name__ == '__main__':
    main()