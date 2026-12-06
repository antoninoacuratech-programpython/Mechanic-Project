/** Web: abre o selector de ficheiros e devolve o ficheiro escolhido (ou `null`). */
export function pickFile(accept: string): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = accept;
    input.onchange = () => resolve(input.files?.[0] ?? null);
    input.click();
  });
}

/** Web: abre o selector de ficheiros e devolve a imagem escolhida (ou `null`). */
export function pickImageFile(): Promise<File | null> {
  return pickFile('image/jpeg,image/png,image/webp');
}
