import os
import subprocess
import json
import re
import shutil

def check_adb_installed():
    try:
        result = subprocess.run(['adb', 'version'], capture_output=True, text=True)
        return result.returncode == 0
    except FileNotFoundError:
        return False

def check_ffmpeg_installed():
    try:
        result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True)
        return result.returncode == 0
    except FileNotFoundError:
        return False

def get_adb_devices():
    try:
        result = subprocess.run(['adb', 'devices'], capture_output=True, text=True)
        if result.returncode != 0:
            return []
        
        lines = result.stdout.strip().split('\n')[1:]
        devices = []
        for line in lines:
            line = line.strip()
            if line:
                parts = line.split('\t')
                if len(parts) >= 2 and parts[1] == 'device':
                    devices.append(parts[0])
        return devices
    except Exception as e:
        return []

def pull_file_from_device(source_path, target_path, max_retries=3):
    for attempt in range(max_retries):
        try:
            result = subprocess.run(
                ['adb', 'pull', source_path, target_path],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                return True, result.stdout, result.stderr
            else:
                if attempt < max_retries - 1:
                    print(f'      重试 ({attempt + 1}/{max_retries})...')
                    subprocess.run(['adb', 'wait-for-device'], timeout=10)
                else:
                    return False, result.stdout, result.stderr
        except Exception as e:
            if attempt < max_retries - 1:
                print(f'      重试 ({attempt + 1}/{max_retries})...')
                subprocess.run(['adb', 'wait-for-device'], timeout=10)
            else:
                return False, '', str(e)
    return False, '', 'Max retries exceeded'

def sanitize_filename(filename):
    invalid_chars = r'[\\/:*?"<>|]'
    sanitized = re.sub(invalid_chars, '_', filename)
    sanitized = sanitized.strip()
    if len(sanitized) > 100:
        sanitized = sanitized[:100]
    return sanitized

def read_entry_json(json_path):
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except Exception as e:
        return None

def merge_m4s_to_mp4(video_path, audio_path, output_path, max_retries=3):
    for attempt in range(max_retries):
        try:
            result = subprocess.run(
                ['ffmpeg', '-i', video_path, '-i', audio_path, '-c', 'copy', output_path],
                capture_output=True, text=True, timeout=120
            )
            if result.returncode == 0:
                return True, result.stdout, result.stderr
            else:
                if attempt < max_retries - 1:
                    print(f'      重试合并 ({attempt + 1}/{max_retries})...')
                else:
                    return False, result.stdout, result.stderr
        except Exception as e:
            if attempt < max_retries - 1:
                print(f'      重试合并 ({attempt + 1}/{max_retries})...')
            else:
                return False, '', str(e)
    return False, '', 'Max retries exceeded'

def get_first_entry_title(bili_download_path, av_id):
    try:
        result = subprocess.run(
            ['adb', 'shell', 'ls', '-la', f'{bili_download_path}/{av_id}'],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            return None
        
        cid_folders = []
        lines = result.stdout.strip().split('\n')
        for line in lines:
            if line and not line.startswith('total'):
                parts = line.split()
                if len(parts) >= 8:
                    name = ' '.join(parts[7:])
                    if name.startswith('c_'):
                        cid_folders.append(name)
        
        if not cid_folders:
            return None
        
        first_cid = cid_folders[0]
        temp_dir = os.path.join(os.environ.get('TEMP', '.'), 'bili_temp')
        if not os.path.exists(temp_dir):
            os.makedirs(temp_dir)
        
        entry_json_device = f'{bili_download_path}/{av_id}/{first_cid}/entry.json'
        success, _, _ = pull_file_from_device(entry_json_device, temp_dir)
        
        if not success:
            return None
        
        entry_json_local = os.path.join(temp_dir, 'entry.json')
        if not os.path.exists(entry_json_local):
            return None
        
        entry_data = read_entry_json(entry_json_local)
        if entry_data:
            title = entry_data.get('title', None)
            try:
                os.remove(entry_json_local)
            except:
                pass
            return title
        return None
    except Exception as e:
        return None

def is_already_downloaded(output_base_dir, title):
    if not title:
        return False
    
    sanitized_title = sanitize_filename(title)
    target_dir = os.path.join(output_base_dir, sanitized_title)
    
    try:
        if os.path.exists(target_dir):
            mp4_files = [f for f in os.listdir(target_dir) if f.endswith('.mp4')]
            if mp4_files:
                return True
        
        counter = 1
        while True:
            alt_dir = os.path.join(output_base_dir, f'{sanitized_title}_{counter}')
            if os.path.exists(alt_dir):
                mp4_files = [f for f in os.listdir(alt_dir) if f.endswith('.mp4')]
                if mp4_files:
                    return True
                counter += 1
            else:
                break
    except Exception as e:
        pass
    
    return False

def is_cid_completed(cid_local_path, filename):
    mp4_file = os.path.join(cid_local_path, f'{filename}.mp4')
    if os.path.exists(mp4_file):
        size = os.path.getsize(mp4_file)
        if size > 1024 * 1024:
            return True
    return False

def process_single_cid(cid_name, bili_download_path, av_id, output_av_dir):
    cid_path_device = f'{bili_download_path}/{av_id}/{cid_name}'
    cid_path_local = os.path.join(output_av_dir, cid_name)
    
    if not os.path.exists(cid_path_local):
        os.makedirs(cid_path_local)
    
    entry_json_device = f'{cid_path_device}/entry.json'
    entry_json_local = os.path.join(cid_path_local, 'entry.json')
    
    if not os.path.exists(entry_json_local):
        print(f'    复制 entry.json...')
        success, stdout, stderr = pull_file_from_device(entry_json_device, cid_path_local)
        if not success:
            print(f'    ✗ 无法复制 entry.json')
            return None, None
    else:
        print(f'    entry.json 已存在')
    
    entry_data = read_entry_json(entry_json_local)
    if not entry_data:
        print(f'    ✗ 无法读取 entry.json')
        return None, None
    
    title = entry_data.get('title', '未知标题')
    page_data = entry_data.get('page_data', {})
    part = page_data.get('part', '')
    page = page_data.get('page', 0)
    
    print(f'    标题: {title[:50]}...')
    print(f'    分P: {part}')
    
    if part:
        filename = f'P{page:02d}_{part}'
    else:
        filename = f'P{page:02d}_{title[:50]}'
    
    filename = sanitize_filename(filename)
    
    if is_cid_completed(cid_path_local, filename):
        size = os.path.getsize(os.path.join(cid_path_local, f'{filename}.mp4'))
        size_str = f'{size / (1024 * 1024):.2f} MB'
        print(f'    ✓ 已存在，跳过 ({size_str})')
        return filename, title
    
    result = subprocess.run(
        ['adb', 'shell', 'ls', '-la', cid_path_device],
        capture_output=True, text=True, timeout=30
    )
    
    quality_folders = []
    if result.returncode == 0:
        lines = result.stdout.strip().split('\n')
        for line in lines:
            if line and not line.startswith('total'):
                parts = line.split()
                if len(parts) >= 8:
                    name = ' '.join(parts[7:])
                    if name.isdigit():
                        quality_folders.append(name)
    
    if not quality_folders:
        print(f'    ✗ 未找到清晰度文件夹')
        return None, title
    
    quality_folder = quality_folders[0]
    video_device = f'{cid_path_device}/{quality_folder}/video.m4s'
    audio_device = f'{cid_path_device}/{quality_folder}/audio.m4s'
    
    video_local = os.path.join(cid_path_local, quality_folder, 'video.m4s')
    audio_local = os.path.join(cid_path_local, quality_folder, 'audio.m4s')
    
    os.makedirs(os.path.dirname(video_local), exist_ok=True)
    
    if not os.path.exists(video_local):
        print(f'    复制 video.m4s...')
        success, stdout, stderr = pull_file_from_device(video_device, os.path.dirname(video_local))
        if not success:
            print(f'    ✗ 无法复制 video.m4s')
            return None, title
    else:
        print(f'    video.m4s 已存在')
    
    if not os.path.exists(audio_local):
        print(f'    复制 audio.m4s...')
        success, stdout, stderr = pull_file_from_device(audio_device, os.path.dirname(audio_local))
        if not success:
            print(f'    ✗ 无法复制 audio.m4s')
            return None, title
    else:
        print(f'    audio.m4s 已存在')
    
    output_mp4 = os.path.join(cid_path_local, f'{filename}.mp4')
    
    if not os.path.exists(output_mp4):
        print(f'    合并为 MP4...')
        success, stdout, stderr = merge_m4s_to_mp4(video_local, audio_local, output_mp4)
        if success:
            size = os.path.getsize(output_mp4)
            size_str = f'{size / (1024 * 1024):.2f} MB'
            print(f'    ✓ 成功 ({size_str})')
        else:
            print(f'    ✗ 合并失败')
            if stderr:
                print(f'      错误: {stderr[:200]}')
            return None, title
    else:
        size = os.path.getsize(output_mp4)
        size_str = f'{size / (1024 * 1024):.2f} MB'
        print(f'    ✓ MP4 已存在 ({size_str})')
    
    return filename, title

def process_av_folder(av_id, bili_download_path, output_base_dir):
    print(f'\n处理 AV: {av_id}')
    
    title = get_first_entry_title(bili_download_path, av_id)
    if title and is_already_downloaded(output_base_dir, title):
        print(f'  ⊙ 已存在，跳过: {title[:50]}...')
        return
    
    output_av_dir = os.path.join(output_base_dir, av_id)
    if not os.path.exists(output_av_dir):
        os.makedirs(output_av_dir)
    
    result = subprocess.run(
        ['adb', 'shell', 'ls', '-la', f'{bili_download_path}/{av_id}'],
        capture_output=True, text=True, timeout=30
    )
    
    if result.returncode != 0:
        print(f'  ✗ 无法访问 AV 文件夹')
        return
    
    cid_folders = []
    lines = result.stdout.strip().split('\n')
    for line in lines:
        if line and not line.startswith('total'):
            parts = line.split()
            if len(parts) >= 8:
                name = ' '.join(parts[7:])
                if name.startswith('c_'):
                    cid_folders.append(name)
    
    if not cid_folders:
        print(f'  未找到 cid 文件夹')
        return
    
    print(f'  找到 {len(cid_folders)} 个分P')
    
    first_title = None
    processed_files = []
    for cid_folder in cid_folders:
        print(f'\n  处理分P: {cid_folder}')
        filename, title = process_single_cid(cid_folder, bili_download_path, av_id, output_av_dir)
        if filename:
            processed_files.append(filename)
        if first_title is None and title:
            first_title = title
    
    if first_title:
        print(f'\n  整理文件结构...')
        
        print(f'  移动 MP4 文件到根目录...')
        for cid_folder in cid_folders:
            cid_path = os.path.join(output_av_dir, cid_folder)
            if os.path.isdir(cid_path):
                for item in os.listdir(cid_path):
                    if item.endswith('.mp4'):
                        src = os.path.join(cid_path, item)
                        dst = os.path.join(output_av_dir, item)
                        if not os.path.exists(dst):
                            shutil.move(src, dst)
        
        mp4_files_check = [f for f in os.listdir(output_av_dir) if f.endswith('.mp4')]
        if not mp4_files_check:
            print(f'  ✗ 未找到已处理的 MP4 文件')
            return
        
        print(f'  找到 {len(mp4_files_check)} 个 MP4 文件')
        
        print(f'  重命名文件夹...')
        sanitized_title = sanitize_filename(first_title)
        new_av_dir = os.path.join(output_base_dir, sanitized_title)
        
        counter = 1
        while os.path.exists(new_av_dir):
            new_av_dir = os.path.join(output_base_dir, f'{sanitized_title}_{counter}')
            counter += 1
        
        try:
            shutil.move(output_av_dir, new_av_dir)
            print(f'  ✓ 重命名为: {sanitized_title}')
            
            print(f'  清理中间文件...')
            for item in os.listdir(new_av_dir):
                item_path = os.path.join(new_av_dir, item)
                if item.startswith('c_') and os.path.isdir(item_path):
                    shutil.rmtree(item_path)
                elif item.endswith('.json'):
                    os.remove(item_path)
            print(f'  ✓ 清理完成')
            
            print(f'\n  最终结果:')
            mp4_files = [f for f in sorted(os.listdir(new_av_dir)) if f.endswith('.mp4')]
            for mp4_file in mp4_files:
                file_path = os.path.join(new_av_dir, mp4_file)
                size = os.path.getsize(file_path)
                size_str = f'{size / (1024 * 1024):.2f} MB'
                print(f'    {mp4_file} ({size_str})')
        except Exception as e:
            print(f'  ✗ 重命名/清理失败: {e}')
            if os.path.exists(output_av_dir):
                print(f'  文件仍保留在原位置: {output_av_dir}')

def get_all_av_folders(bili_download_path):
    try:
        result = subprocess.run(
            ['adb', 'shell', 'ls', '-la', bili_download_path],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            return []
        
        av_folders = []
        lines = result.stdout.strip().split('\n')
        for line in lines:
            if line and not line.startswith('total'):
                parts = line.split()
                if len(parts) >= 8:
                    name = ' '.join(parts[7:])
                    if name.isdigit():
                        av_folders.append(name)
        return av_folders
    except Exception as e:
        return []

def main():
    print('=' * 60)
    print('B站缓存视频处理工具（支持断点续传）')
    print('=' * 60)
    
    bili_download_path = '/storage/emulated/0/Android/data/tv.danmaku.bili/download'
    output_base_dir = r'C:\Users\10717\PycharmProjects\BliLiDownload\B站缓存'
    
    if not check_adb_installed():
        print('错误: 未找到 ADB')
        return
    
    if not check_ffmpeg_installed():
        print('错误: 未找到 FFmpeg')
        return
    
    devices = get_adb_devices()
    if not devices:
        print('错误: 未找到连接的设备')
        return
    
    print(f'找到设备: {devices[0]}')
    print(f'输出目录: {output_base_dir}')
    
    if not os.path.exists(output_base_dir):
        os.makedirs(output_base_dir)
    
    print(f'\n扫描手机B站缓存目录...')
    target_av_ids = get_all_av_folders(bili_download_path)
    
    if not target_av_ids:
        print('未找到任何缓存视频！')
        return
    
    print(f'找到 {len(target_av_ids)} 个缓存视频')
    print(f'\n开始处理（已下载/部分下载的将自动跳过）...')
    
    skipped_count = 0
    processed_count = 0
    
    for av_id in target_av_ids:
        title = get_first_entry_title(bili_download_path, av_id)
        if title and is_already_downloaded(output_base_dir, title):
            print(f'\n处理 AV: {av_id}')
            print(f'  ⊙ 已存在，跳过: {title[:50]}...')
            skipped_count += 1
        else:
            process_av_folder(av_id, bili_download_path, output_base_dir)
            processed_count += 1
    
    print('\n' + '=' * 60)
    print(f'处理完成！')
    print(f'  新下载: {processed_count} 个视频')
    print(f'  已跳过: {skipped_count} 个视频')

if __name__ == '__main__':
    main()
