# ha-enoceanmqtt

Helmchart for ha-enoceanmqtt

The CI publishes development charts with a unique prerelease version such as
`1.0.1-dev.123456789`. The chart `appVersion` points to the immutable Docker
SHA tag used by that build. Release tags such as `v1.1.0` produce chart and
image version `1.1.0`.

**Homepage:** <https://github.com/ChristopheHD/HA_enoceanmqtt>

## Values

This document provides detailed configuration options for the Home Assistant Helm chart.

To expose metrics and create a Prometheus Operator monitor, enable both
`metrics.enabled` and `metrics.podMonitor.enabled`. The `PodMonitor`
resource requires the Prometheus Operator CRD to be installed in the cluster.
When `metrics.lastSeen.enabled` is enabled, the last-seen gauge includes the
`name`, `address`, `rorg`, `func`, and `type` labels.
To provision the included Grafana dashboard through the Grafana sidecar,
enable `grafana.dashboard.enabled`. The dashboard ConfigMap is labeled
`grafana_dashboard: "1"`; additional labels and annotations can be supplied
through `grafana.dashboard.labels` and `grafana.dashboard.annotations`. The
device table is populated when both `metrics.enabled` and
`metrics.lastSeen.enabled` are enabled.
The liveness probe checks the local HTTP server and the readiness probe checks
MQTT connectivity; both are independent from the metrics endpoint.

| Parameter | Description | Default |
| --------- | ----------- | ------- |
| `namespaceOverride` | Override the namespace | `.Release.Namespace` |
| `image.repository` | Repository for the image | |
| `image.pullPolicy` | Image pull policy | `IfNotPresent` |
| `image.tag` | Overrides the image tag (default is the chart appVersion) | `""` |
| `image.imagePullSecrets` | List of imagePullSecrets for private image repositories | `[]` |
| `nameOverride` | Override the default name of the Helm chart | `""` |
| `fullnameOverride` | Override the default full name of the Helm chart | `""` |
| `serviceAccount.create` | Specifies whether a service account should be created | `true` |
| `serviceAccount.annotations` | Annotations to add to the service account | `{}` |
| `serviceAccount.name` | The name of the service account to use | `""` |
| `podAnnotations` | Annotations to add to the pod | `{}` |
| `deploymentAnnotations` | Annotations to add to the Deployment | `{}` |
| `securityContext` | Container security context settings | `{}` |
| `podSecurityContext` | Pod security context settings | `{}` |
| `env` | Environment variables | `[]` |
| `envFrom` | Use environment variables from ConfigMaps or Secrets | `[]` |
| `resources` | Resource settings for the container | `{}` |
| `nodeSelector` | Node selector settings for scheduling the pod on specific nodes | `{}` |
| `tolerations` | Tolerations settings for scheduling the pod based on node taints | `[]` |
| `affinity` | Affinity settings for controlling pod scheduling | `{}` |
| `priorityClassName` | Priority class name for pods | `""` |
| `networkPolicy.cilium.egress` | Cilium network policy egress https://docs.cilium.io/en/stable/security/policy/ | `[]` |
| `networkPolicy.cilium.ingress` | Cilium network policy ingress https://docs.cilium.io/en/stable/security/policy/ | `[]` |
| `networkPolicy.egress`  | Kubernetes egress spec https://kubernetes.io/docs/concepts/services-networking/network-policies/ | `[]` |
| `networkPolicy.enabled` | Enable network policy management | `false` |
| `networkPolicy.flavor` | Network policy mode in kubernetes, cilium | `kubernetes` |
| `networkPolicy.ingress`  | Kubernetes ingress spec https://kubernetes.io/docs/concepts/services-networking/network-policies/| `[]` |
| `persistence.enabled` | Enables the creation of a Persistent Volume Claim (PVC) | `false` |
| `persistence.accessMode` | The access mode of the PVC. | `ReadWriteOnce` |
| `persistence.size` | The size of the PVC to create. | `5Gi` |
| `persistence.storageClass` | The storage class to use for the PVC. If empty, the default storage class is used. | `""` |
| `persistence.existingVolume` | The name of an existing Persistent Volume to bind to when using StatefulSet. This bypasses dynamic provisioning. | `""` |
| `persistence.existingClaim` | The name of an existing PVC to use when using Deployment. | `""` |
| `persistence.matchLabels` | Label selectors to apply when binding to an existing Persistent Volume. | `{}` |
| `persistence.matchExpressions` | Expression selectors to apply when binding to an existing Persistent Volume. | `{}` |
| `persistence.annotations` | Annotations to add to the PVC. | `{}` |
| `extraVolumes` | Additional volumes to be mounted in the container | `[]` |
| `extraVolumeMounts` | Additional volume mounts to be mounted in the container | `[]` |
| `configMount` | Mount spec for config, allow override | `[]` |
| `initContainers` | List of initialization containers | `[]` |
| `enoceanmqtt` | Software configuration bloc, see values for details | `{}` |
| `metrics.enabled` | Enable the Prometheus metrics endpoint | `false` |
| `metrics.port` | Port exposed by the Prometheus metrics endpoint | `8000` |
| `metrics.lastSeen.enabled` | Enable per-device last-seen metrics | `false` |
| `metrics.podMonitor.enabled` | Create a Prometheus Operator PodMonitor | `false` |
| `metrics.podMonitor.interval` | PodMonitor scrape interval | `30s` |
| `metrics.podMonitor.scrapeTimeout` | PodMonitor scrape timeout | `10s` |
| `grafana.dashboard.enabled` | Create the Grafana dashboard ConfigMap | `false` |
| `grafana.dashboard.labels` | Additional labels for Grafana dashboard discovery | `{}` |
| `grafana.dashboard.annotations` | Annotations for the Grafana dashboard ConfigMap | `{}` |
| `livenessProbe.enabled` | Enable the local HTTP liveness probe | `true` |
| `livenessProbe.port` | Local HTTP liveness port | `8080` |
| `readinessProbe.enabled` | Enable the MQTT readiness probe | `true` |
