import getpass
import telnetlib
import time
import re
import logging
from logging.handlers import RotatingFileHandler
from typing import List


LOGGER_NAME = "network_automation"
LOG_FILE = "network_automation.log"


def setup_logger(level=logging.INFO):
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)

        fh = RotatingFileHandler(LOG_FILE, maxBytes=2_000_000, backupCount=3)
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def configure_host(host: str, user: str, password: str, logger: logging.Logger) -> None:
    """Conecta por Telnet e aplica configurações base no host com tratamento robusto."""
    tn = None
    max_connect_retries = 3

    for attempt in range(1, max_connect_retries + 1):
        try:
            logger.info("Conectando em %s (tentativa %d/%d)", host, attempt, max_connect_retries)
            tn = telnetlib.Telnet(host, timeout=10)
            break
        except Exception as exc:
            logger.warning("Falha ao conectar em %s: %s", host, exc)
            if attempt < max_connect_retries:
                time.sleep(2)
            else:
                logger.error("Nao foi possivel conectar em %s apos %d tentativas", host, max_connect_retries)
                return

    def send(cmd: str, delay: float = 0.03):
        try:
            tn.write(cmd.encode('ascii') + b"\n")
            time.sleep(delay)
        except (BrokenPipeError, OSError) as exc:
            logger.error("Erro ao enviar comando para %s: %s", host, exc)
            raise

    try:
        # Tentar detectar prompts de username/password (case-insensitive)
        try:
            idx, match, text = tn.expect([b"[Uu]sername[: ]", b"[Pp]assword[: ]"], timeout=5)
            if idx == 0:
                tn.write(user.encode('ascii') + b"\n")
                # aguardar password prompt
                tn.expect([b"[Pp]assword[: ]"], timeout=5)
                tn.write(password.encode('ascii') + b"\n")
            elif idx == 1:
                tn.write(password.encode('ascii') + b"\n")
            else:
                # sem prompt claro, tentar enviar credenciais de qualquer forma
                tn.write(user.encode('ascii') + b"\n")
                tn.write(password.encode('ascii') + b"\n")
        except Exception:
            logger.debug("Prompts padrão não detectados em %s, enviando credenciais direto", host)
            try:
                tn.write(user.encode('ascii') + b"\n")
                tn.write(password.encode('ascii') + b"\n")
            except Exception:
                pass

        # Breve espera e limpeza de buffer
        time.sleep(0.2)
        try:
            _ = tn.read_very_eager()
        except Exception:
            pass

        # Tentar entrar em modo privilegiado
        try:
            send("enable", delay=0.05)
            # tentativa simples de fornecer senha de enable se pedirem
            try:
                idx, *_ = tn.expect([b"[Pp]assword[: ]"], timeout=2)
                if idx == 0:
                    send("cisco", delay=0.05)
            except Exception:
                pass
        except Exception as exc:
            logger.error("Nao foi possivel entrar em modo enable em %s: %s", host, exc)
            return

        # Entrar em modo de configuracao
        try:
            send("configure terminal", delay=0.05)
        except Exception as exc:
            logger.error("Erro ao entrar em modo de configuracao em %s: %s", host, exc)
            return

        # Ajustar hostname com base no ultimo octeto
        last_octet = host.split('.')[-1]
        try:
            send(f"hostname SWACCESSO{last_octet}")
        except Exception as exc:
            logger.warning("Erro ao definir hostname em %s: %s", host, exc)

        # Configuracoes iniciais
        try:
            send("username cisco privilege 15 secret cisco123")
            send("no ip domain-lookup")
            send("vlan 10")
            send("name TECNOLOGIA")
            send("exit")
            send("interface range GigabitEthernet 0/1-2")
            send("switchport mode access")
            send("switchport access vlan 10")
            send("description TECNOLOGIA")
            send("exit")
            send("line console 0")
            send("history size 256")
            send("login local")
            send("exec-timeout 3")
            send("session-timeout 3")
            send("session-limit 2")
            send("logging synchronous")
            send("exit")
        except Exception as exc:
            logger.error("Erro ao enviar configuracoes iniciais para %s: %s", host, exc)
            return

        # Criar VLANs 11-20 de forma controlada
        try:
            for n in range(11, 21):
                try:
                    send(f"vlan {n}")
                    send(f"name VLAN_{n}")
                    if n % 10 == 0:
                        logger.info("%s: criado VLAN %d", host, n)
                except (BrokenPipeError, OSError) as exc:
                    logger.error("Conexao perdida com %s durante criacao de VLANs: %s", host, exc)
                    return
        except Exception as exc:
            logger.error("Erro inesperado criando VLANs em %s: %s", host, exc)
            return

        # Encerrar e salvar
        try:
            send("end")
            send("write memory", delay=0.2)
        except Exception as exc:
            logger.warning("Erro ao salvar configuracao em %s: %s", host, exc)

        # Ler e logar saida
        try:
            out = tn.read_very_eager().decode('ascii', errors='ignore')
            if out:
                logger.debug("Saida de %s:\n%s", host, out)
        except Exception:
            pass

    except Exception as exc:
        logger.exception("Erro ao configurar %s: %s", host, exc)
    finally:
        if tn:
            try:
                tn.close()
            except Exception:
                pass


if __name__ == "__main__":
    logger = setup_logger()

    # Ajuste a lista de hosts conforme seu ambiente
    hosts: List[str] = [
        "172.20.30.1",
        "172.20.30.2",
        "172.20.30.3",
        "172.20.30.4",
        "172.20.30.5",
        "172.20.30.6",
        "172.20.30.7",
        "172.20.30.8",
        "172.20.30.9",
        "172.20.30.10",
        "172.20.30.11",
        "172.20.30.12",
        "172.20.30.13",
        "172.20.30.14",
        "172.20.30.15",
    ]

    user = input("Usuario: ")
    password = getpass.getpass()

    for host in hosts:
        configure_host(host, user, password, logger)