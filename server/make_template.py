"""Write azure-template.json, the form in which Azure makes the Fire Atlas server.

    python server/make_template.py

The form asks for NASA's key as a secret: Azure hides it while it is typed, keeps it
out of the list of deployments, and hands it to the server encrypted.
"""
import json
from pathlib import Path

# Azure wants a key for remote login. Its other half was thrown away when it was made, and remote login is closed anyway.
LOCK = "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQC/d1a6iLc53R1/qCxQbPqCCPgUO9Gj3DAjEUEkIgeJf29FOdL0qFlc93WAObBYF91sRABqoiprLChCEhE/B2ist/KZkAavXrQV9IEEBAf5WrT8aX1rMqwqmc1Y1WF///PDp7SeMILoFnjUJwBvyrXnDb/Y1ITrUct9vPvUMOQjPL+Q2+Z99ECl76Otr7iXI3Um+KmqaUWjXJeOCkfVitTUu/4JwWJ8dbUQB93fYOeeQFP2P2c9cTvngivX/poD8uJIJbGLaZiebB+M1DDLDIOe+yfE4uNyRNVWrXvL7KNvbqEgKlZFu2hYUGkDAU8FP/uHpN917nOmKMp8Q6VBnSbXdKxgmt4ZsF5V2e6a9VRZSTa772rh1yeLkpJl6vrF4oNnJKMSeCBy+VzqbxO9pA6L4tdEqaar1gR4CXjKpc8Gm++VWWSQ2x83EttT+XP7btl6ZgKqc0fvkw+WdQISDVxPDNZFII/2W1iKawJUnxokm29jXts7y9Gu8bi9+UMRA+U= fire-atlas-closed"
BOOT = r"""#!/bin/sh
set -eu
export DEBIAN_FRONTEND=noninteractive HOME=/root
for n in 1 2 3 4 5 6; do apt-get update -q && apt-get install -yq git ca-certificates && break; sleep $((n * 10)); done
mkdir -p /opt/fireatlas
[ -d /opt/fireatlas/app/.git ] || for n in 1 2 3 4 5 6; do
  git clone -q --depth 1 --branch main https://github.com/SAYANDEEP-2003/Fire-Atlas.git /opt/fireatlas/app && break; sleep $((n * 10)); done
status=0
bash /opt/fireatlas/app/server/setup.sh || status=$?
# This script holds the key, so it does not stay on the server.
find /var/lib/waagent/custom-script -name 'script*' -type f -exec shred -u {} + 2>/dev/null || true
exit $status
"""
HEAD = "[base64(concat('#!/bin/sh\nexport DOMAIN=', variables('domain'), ' FIRMS_KEY_B64=', base64(parameters('nasaKey')), '\n', variables('boot')))]"
ARM = "[startsWith(parameters('size'), 'Standard_B2p')]"


def name(kind: str, *parts: str) -> str:
    return "[resourceId('" + kind + "', " + ", ".join(f"'{part}'" for part in parts) + ")]"


NET = "Microsoft.Network/"
where = {"location": "[parameters('location')]"}
template = {
    "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
    "contentVersion": "1.0.0.0",
    "parameters": {
        "location": {"type": "string", "defaultValue": "centralindia", "metadata": {"description": "Where the server stands."}},
        "siteName": {"type": "string", "defaultValue": "fire-atlas", "minLength": 3, "maxLength": 40,
                     "metadata": {"description": "The first part of the website's address."}},
        "size": {"type": "string", "defaultValue": "Standard_B2pts_v2", "allowedValues": ["Standard_B2pts_v2", "Standard_B2ats_v2", "Standard_B1s"],
                 "metadata": {"description": "The free monthly hours of Azure for Students are counted for each of these sizes separately."}},
        "nasaKey": {"type": "securestring", "defaultValue": "",
                    "metadata": {"description": "Your NASA FIRMS map key. It is hidden, and only the server's import service gets it."}},
        "loginLock": {"type": "string", "defaultValue": LOCK, "metadata": {"description": "A public key that Azure asks for. Remote login is closed, so nobody can use it."}},
    },
    "variables": {"domain": "[toLower(concat(parameters('siteName'), '.', parameters('location'), '.cloudapp.azure.com'))]", "boot": BOOT.split("\n", 1)[1]},
    "resources": [
        {"type": NET + "networkSecurityGroups", "apiVersion": "2023-09-01", "name": "fire-atlas-nsg", **where, "properties": {"securityRules": [
            {"name": "web", "properties": {"priority": 100, "direction": "Inbound", "access": "Allow", "protocol": "Tcp", "sourceAddressPrefix": "*",
                                           "sourcePortRange": "*", "destinationAddressPrefix": "*", "destinationPortRanges": ["80", "443"]}},
            {"name": "nothing-else", "properties": {"priority": 4000, "direction": "Inbound", "access": "Deny", "protocol": "*", "sourceAddressPrefix": "*",
                                                    "sourcePortRange": "*", "destinationAddressPrefix": "*", "destinationPortRange": "*"}}]}},
        {"type": NET + "publicIPAddresses", "apiVersion": "2023-09-01", "name": "fire-atlas-ip", **where, "sku": {"name": "Standard"},
         "properties": {"publicIPAllocationMethod": "Static", "dnsSettings": {"domainNameLabel": "[toLower(parameters('siteName'))]"}}},
        {"type": NET + "virtualNetworks", "apiVersion": "2023-09-01", "name": "fire-atlas-net", **where,
         "dependsOn": [name(NET + "networkSecurityGroups", "fire-atlas-nsg")],
         "properties": {"addressSpace": {"addressPrefixes": ["10.20.0.0/16"]}, "subnets": [
             {"name": "main", "properties": {"addressPrefix": "10.20.0.0/24", "networkSecurityGroup": {"id": name(NET + "networkSecurityGroups", "fire-atlas-nsg")}}}]}},
        {"type": NET + "networkInterfaces", "apiVersion": "2023-09-01", "name": "fire-atlas-nic", **where,
         "dependsOn": [name(NET + "publicIPAddresses", "fire-atlas-ip"), name(NET + "virtualNetworks", "fire-atlas-net")],
         "properties": {"ipConfigurations": [{"name": "main", "properties": {
             "privateIPAllocationMethod": "Dynamic", "subnet": {"id": name(NET + "virtualNetworks/subnets", "fire-atlas-net", "main")},
             "publicIPAddress": {"id": name(NET + "publicIPAddresses", "fire-atlas-ip")}}}]}},
        {"type": "Microsoft.Compute/virtualMachines", "apiVersion": "2024-03-01", "name": "fire-atlas", **where,
         "dependsOn": [name(NET + "networkInterfaces", "fire-atlas-nic")],
         "properties": {
             "hardwareProfile": {"vmSize": "[parameters('size')]"},
             "storageProfile": {
                 "imageReference": {"publisher": "Canonical", "offer": "ubuntu-24_04-lts", "sku": f"[if({ARM[1:-1]}, 'server-arm64', 'server')]", "version": "latest"},
                 "osDisk": {"name": "fire-atlas-disk", "createOption": "FromImage", "diskSizeGB": 64, "managedDisk": {"storageAccountType": "Premium_LRS"},
                            "deleteOption": "Delete"}},
             "osProfile": {"computerName": "fire-atlas", "adminUsername": "keeper", "linuxConfiguration": {
                 "disablePasswordAuthentication": True, "ssh": {"publicKeys": [{"path": "/home/keeper/.ssh/authorized_keys", "keyData": "[parameters('loginLock')]"}]}}},
             "networkProfile": {"networkInterfaces": [{"id": name(NET + "networkInterfaces", "fire-atlas-nic")}]}}},
        {"type": "Microsoft.Compute/virtualMachines/extensions", "apiVersion": "2024-03-01", "name": "fire-atlas/setup", **where,
         "dependsOn": [name("Microsoft.Compute/virtualMachines", "fire-atlas")],
         "properties": {"publisher": "Microsoft.Azure.Extensions", "type": "CustomScript", "typeHandlerVersion": "2.1", "autoUpgradeMinorVersion": True,
                        "settings": {}, "protectedSettings": {"script": HEAD}}},
    ],
    "outputs": {"progress": {"type": "string", "value": "[concat('https://', variables('domain'), '/progress')]"}},
}
Path(__file__).with_name("azure-template.json").write_text(json.dumps(template, indent=1) + "\n", encoding="utf-8")
