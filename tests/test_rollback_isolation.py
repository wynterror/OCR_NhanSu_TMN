"""Regression fixtures based on real Docker Desktop committed metadata."""
import copy
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from verify_postgres17_backup import private_probe_label_arguments,rollback_boot_safety,same_docker_mount_source,rollback_runtime_port_safety


def candidate():
    return {'State':{'Running':False},'HostConfig':{'NetworkMode':'private','PortBindings':{},'ReadonlyRootfs':True},
            'Mounts':[{'Source':'D:/OCR_Quyet_Dinh/.cache/backup-new/storage','Destination':'/app/storage','RW':False}],
            'Config':{'Env':['DATABASE_URL=private-test-only'],'ExposedPorts':{'8000/tcp':{}}}}


def checks(value):
    return rollback_boot_safety(value,'private','D:/OCR_Quyet_Dinh/.cache/backup-new/storage','private-test-only')


def test_internal_exposed_port_is_allowed_without_any_host_binding():
    assert all(checks(candidate()).values())


@pytest.mark.parametrize('binding',[
    {'8000/tcp':[{'HostIp':'0.0.0.0','HostPort':'8001'}]},
    {'8000/tcp':[{'HostIp':'','HostPort':''}]}, # Docker Desktop empty label allocates a host port
    {'8000/tcp':[{'HostIp':'127.0.0.1','HostPort':'0'}]},
])
def test_every_host_binding_is_blocked_including_ephemeral(binding):
    value=candidate();value['HostConfig']['PortBindings']=binding
    assert not checks(value)['no_host_port_bindings']


@pytest.mark.parametrize('mutation,failed',[
    (lambda v:v['Mounts'][0].update(Source='D:/OCR_Quyet_Dinh/storage'),'backup_storage_source'),
    (lambda v:v['Mounts'][0].update(RW=True),'single_readonly_storage_mount'),
    (lambda v:v['Config'].update(Env=['DATABASE_URL=production-not-allowed']),'private_database_url'),
    (lambda v:v['HostConfig'].update(NetworkMode='production'),'private_network'),
    (lambda v:v['State'].update(Running=True),'not_started'),
])
def test_unsafe_candidate_is_blocked_before_start(mutation,failed):
    value=candidate();mutation(value)
    assert not checks(value)[failed]


def test_desktop_metadata_overrides_do_not_touch_provenance_or_startup():
    labels={'desktop.docker.io/binds/0/Source':'D:/OCR_Quyet_Dinh/storage',
            'desktop.docker.io/binds/0/SourceKind':'hostFile','desktop.docker.io/binds/0/Target':'/app/storage',
            'desktop.docker.io/ports.scheme':'v2','desktop.docker.io/ports/8000/tcp':'0.0.0.0:8001',
            'ocr.rollback.source-container':'source-id','com.docker.compose.service':'app'}
    before=copy.deepcopy(labels)
    args=private_probe_label_arguments(labels)
    assert labels==before
    assert args[::2]==['--label']*(len(args)//2)
    overrides=dict(item.split('=',1) for item in args[1::2])
    assert overrides['desktop.docker.io/ports/8000/tcp']=='[]'
    assert overrides['desktop.docker.io/binds/0/Source']==''
    assert overrides['desktop.docker.io/ports.scheme']=='v2'
    assert 'ocr.rollback.source-container' not in overrides and 'com.docker.compose.service' not in overrides


def test_mount_source_requires_exact_path_not_matching_suffix():
    expected='D:/OCR_Quyet_Dinh/.cache/backup-new/storage'
    assert same_docker_mount_source('/run/desktop/mnt/host/d/OCR_Quyet_Dinh/.cache/backup-new/storage',expected)
    assert same_docker_mount_source('/host_mnt/d/OCR_Quyet_Dinh/.cache/backup-new/storage',expected)
    assert not same_docker_mount_source('D:/other/.cache/backup-new/storage',expected)


def runtime_candidate():
    return {'HostConfig':{'PortBindings':{'8000/tcp':[{'HostIp':'','HostPort':''}]}},
            'NetworkSettings':{'Ports':{'8000/tcp':[]}}}


def test_measured_desktop_runtime_placeholder_is_not_an_actual_binding():
    assert all(rollback_runtime_port_safety(runtime_candidate(),True).values())


@pytest.mark.parametrize('endpoint',[
    {'HostIp':'0.0.0.0','HostPort':'8001'},
    {'HostIp':'127.0.0.1','HostPort':'5433'},
    {'HostIp':'0.0.0.0','HostPort':'55123'},
])
def test_concrete_runtime_endpoint_is_always_denied(endpoint):
    value=runtime_candidate();value['NetworkSettings']['Ports']['8000/tcp']=[endpoint]
    assert not rollback_runtime_port_safety(value,True)['no_actual_host_endpoint']


def test_runtime_placeholder_requires_private_internal_network_and_no_explicit_request():
    assert not rollback_runtime_port_safety(runtime_candidate(),False)['internal_network']
    value=runtime_candidate();value['HostConfig']['PortBindings']['8000/tcp'][0]['HostPort']='8001'
    assert not rollback_runtime_port_safety(value,True)['no_explicit_host_request']
