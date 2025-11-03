import kopf
import kubernetes.client as k8s
import logging

# Set up logging for better visibility in the pod logs
logger = logging.getLogger(__name__)

# Define the Custom Resource (CR) the operator will watch.
# NOTE: This assumes you have already created a CRD for the 'kappians.v1.crd.k8s.appian.com' group/kind.
API_GROUP = 'crd.k8s.appian.com'
CR_PLURAL = 'kappians'

@kopf.on.create(API_GROUP, CR_PLURAL)
def create_pod_and_pvc_on_kappian_create(spec, name, namespace, logger, **kwargs):
    """
    Called when a new 'Kappian' custom resource is created.
    It creates a non-adopted PVC (for retention) and an adopted Pod (for deletion).
    """
    
    # 1. Instantiate the Kubernetes CoreV1Api client
    core_api = k8s.CoreV1Api()

    # Define names for the resources
    pvc_name = f'kappian-pvc-{name}'
    pod_name = f'kappian-pod-{name}'
    
    # --- PVC DEFINITION AND CREATION (NOT ADOPTED) ---
    
    # 2. Define the PVC specification (Requesting 1Gi storage)
    pvc_body = k8s.V1PersistentVolumeClaim(
        api_version='v1',
        kind='PersistentVolumeClaim',
        metadata=k8s.V1ObjectMeta(
            name=pvc_name,
            namespace=namespace,
            labels={'app': 'kappian-controlled', 'parent-kappian': name}
        ),
        spec=k8s.V1PersistentVolumeClaimSpec(
            access_modes=['ReadWriteOnce'],
            resources=k8s.V1ResourceRequirements(
                requests={'storage': '1Gi'}
            )
            # storageClassName: 'standard' # Uncomment and adjust if you need a specific StorageClass
        )
    )

    # 3. CRITICAL CHANGE: WE DO NOT CALL kopf.adopt(pvc_body) HERE.
    # This prevents the owner reference from being set, ensuring the PVC persists 
    # after the Kappian resource is deleted.
    logger.info(f"PVC definition created for {name}, but NOT adopted. It will be retained on Kappian deletion.")


    # 3. CRITICAL CHANGE: Check if the PVC already exists before creating it.
    try:
        core_api.create_namespaced_persistent_volume_claim(
            namespace=namespace,
            body=pvc_body
        )
        logger.info(f"PVC {pvc_name} created successfully.")
    except k8s.ApiException as e:
        # Check if the error is a 409 Conflict (resource already exists)
        if e.status == 409:
            logger.warning(f"PVC {pvc_name} already exists. Skipping creation and proceeding with Pod creation.")
            # We can optionally fetch the existing PVC here if we needed to check its specs,
            # but for this logic, skipping creation is enough.
        else:
            # Re-raise the error if it's not a conflict
            logger.error(f"Error creating PVC: {e}")
            raise kopf.PermanentError(f"Failed to create PVC: {e}")

    # --- POD DEFINITION AND CREATION (ADOPTED) ---

    # 5. Define the Pod specification
    pod_body = k8s.V1Pod(
        api_version='v1',
        kind='Pod',
        metadata=k8s.V1ObjectMeta(
            name=pod_name,
            namespace=namespace,
            labels={'app': 'kappian-controlled', 'parent-kappian': name}
        ),
        spec=k8s.V1PodSpec(
            # Define the volume that uses the PVC
            volumes=[
                k8s.V1Volume(
                    name='pvc-storage',
                    persistent_volume_claim=k8s.V1PersistentVolumeClaimVolumeSource(
                        claim_name=pvc_name
                    )
                )
            ],
            containers=[
                k8s.V1Container(
                    name='nginx-container',
                    image='nginx:latest',
                    ports=[k8s.V1ContainerPort(container_port=80)],
                    # Mount the volume inside the container
                    volume_mounts=[
                        k8s.V1VolumeMount(
                            name='pvc-storage',
                            mount_path='/usr/share/nginx/html' # Nginx standard content directory
                        )
                    ]
                )
            ]
        )
    )

    # 6. Adopt the Pod
    # This ensures the Pod is deleted by the Kubernetes Garbage Collector when Kappian is deleted.
    kopf.adopt(pod_body)
    logger.info(f"Pod definition adopted by {name} in namespace {namespace}. Pod will be deleted.")

    # 7. Create the Pod in Kubernetes
    try:
        core_api.create_namespaced_pod(
            namespace=namespace,
            body=pod_body
        )
        logger.info(f"Pod {pod_name} created successfully, mounting {pvc_name}.")
        
        # 8. Return combined status information
        return {
            'pvc_name': pvc_name,
            'pod_name': pod_name,
            'message': 'PVC created (retained). Pod created (deleted with Kappian).'
        }

    except k8s.ApiException as e:
        logger.error(f"Error creating Pod: {e}")
        # Signal a permanent error to Kopf to stop retrying this handler
        raise kopf.PermanentError(f"Failed to create Pod: {e}")


@kopf.on.delete(API_GROUP, CR_PLURAL)
def delete_pod_and_pvc_on_kappian_delete(name, namespace, logger, **kwargs):
    """
    Called when a 'Kappian' custom resource is deleted.
    Confirms that the Pod will be deleted via garbage collection, but the PVC will remain.
    """
    logger.info(
        f"Deletion requested for Kappian '{name}' in namespace '{namespace}'. "
        f"The adopted Pod will be deleted by the Kubernetes garbage collector. The PVC is retained."
    )
    # The handler completes, and Kopf removes the finalizer, allowing the CR to be fully deleted.
    return {'message': 'Kappian finalized. Pod cleanup delegated to GC. PVC retained.'}

