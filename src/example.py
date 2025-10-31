import kopf


@kopf.on.resume('kappians')
def resume_fn_1(**kwargs):
    print(f'RESUMED 1st')


@kopf.on.create('kappians')
def create_fn_1(**kwargs):
    print('CREATED 1st')



@kopf.on.create('kappians')
def create_fn_2(**kwargs):
    print('CREATED 2nd')


@kopf.on.delete('kappians')
def delete_fn_1(**kwargs):
    print('DELETED 1st')


@kopf.on.delete('kappians')
def delete_fn_2(**kwargs):
    print('DELETED 2nd')


@kopf.on.field('kappians', field='spec.field')
def field_fn(old, new, **kwargs):
    print(f'FIELD CHANGED: {old} -> {new}')
