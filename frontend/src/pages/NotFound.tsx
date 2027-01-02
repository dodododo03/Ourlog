import { Link } from "wouter";
import { PlainPage } from "@/components/AppFrame";

export default function NotFound() {
  return (
    <PlainPage>
      <h1>없는 페이지예요.</h1>
      <p className="plain-text">주소가 바뀌었거나 잘못 입력됐을 수 있어요.</p>
      <Link className="main-action" href="/">홈으로 돌아가기</Link>
    </PlainPage>
  );
}
