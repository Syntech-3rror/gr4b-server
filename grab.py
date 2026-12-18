"""Oracle 무료 서버(chagok)가 없으면 한 번 만들어 본다. 이미 있으면 done=yes."""
import json, os, sys, time
import oci

HOME = os.path.expanduser('~/grab')
cfg = oci.config.from_file(f'{HOME}/config')
env = json.load(open(f'{HOME}/env.json'))
cc = oci.core.ComputeClient(cfg, retry_strategy=oci.retry.NoneRetryStrategy())
C = env['compartment']


def out(k, v):
    with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as f:
        f.write(f'{k}={v}\n')


live = [i for i in cc.list_instances(C).data
        if i.lifecycle_state not in ('TERMINATED', 'TERMINATING')]
def public_ip(inst_id):
    vn = oci.core.VirtualNetworkClient(cfg)
    for _ in range(36):  # 최대 6분 기다림
        atts = cc.list_vnic_attachments(C, instance_id=inst_id).data
        for a in atts:
            if a.lifecycle_state == 'ATTACHED':
                ip = vn.get_vnic(a.vnic_id).data.public_ip
                if ip:
                    return ip
        time.sleep(10)
    return '아직 없음'


def finish(inst):
    ip = public_ip(inst.id)
    print('서버:', inst.shape, '공인 IP 확인됨')
    out('done', 'yes')
    out('shape', inst.shape)
    out('ip', ip)
    sys.exit(0)


if live:
    print('이미 서버 있음:', [(i.shape, i.lifecycle_state) for i in live])
    finish(live[0])

pub = open(f'{HOME}/chagok.pub').read().strip()
M = oci.core.models
tries = [
    ('VM.Standard.A1.Flex', env['img_a'], M.LaunchInstanceShapeConfigDetails(ocpus=1, memory_in_gbs=6)),
    ('VM.Standard.E2.1.Micro', env['img_e'], None),
]
for shape, img, sc in tries:
    d = M.LaunchInstanceDetails(
        compartment_id=C, availability_domain=env['ad'], shape=shape, shape_config=sc,
        display_name='chagok', metadata={'ssh_authorized_keys': pub},
        source_details=M.InstanceSourceViaImageDetails(image_id=img),
        create_vnic_details=M.CreateVnicDetails(subnet_id=env['sub'], assign_public_ip=True))
    try:
        r = cc.launch_instance(d)
        print('OK', shape, r.data.lifecycle_state)
        finish(r.data)
    except oci.exceptions.ServiceError as e:
        print(shape, e.status, e.message)
print('이번엔 자리 없음')
