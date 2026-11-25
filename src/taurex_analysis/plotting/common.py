"""Configure the noninteractive Matplotlib backend and shared pyplot import."""
import os
os.environ.setdefault('MPLCONFIGDIR', '/tmp/taurex-analysis-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
