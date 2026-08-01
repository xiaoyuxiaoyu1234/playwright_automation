import sys
sys.path.insert(0, r'\Javaproject\test\playwright_automation')

from config.settings import get_settings

s = get_settings()
print(f'base_dir: {s.base_dir}')
print(f'channels_file: {s.channels_file}')
print(f'exists: {s.channels_file.exists()}')
