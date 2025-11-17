from pathlib import Path
import qcodes as qc
from qcodes.dataset import initialise_or_create_database_at, load_by_id
from measureit import get_path
from qmeasure_plot import auto_plot, plot_queue_sequence, sweep2d

db_path = get_path('databases') / 'Test_database.db'
qc.config.core.db_location = str(db_path)
initialise_or_create_database_at(db_path)

ds2d = load_by_id(6)
fig2d = sweep2d.plot_heatmap(ds2d, size=(440, 300), show_metadata=True, colorscale='Viridis')
fig2d.show()